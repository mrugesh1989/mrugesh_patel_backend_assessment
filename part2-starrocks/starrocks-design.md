# StarRocks / MPP Design Notes

## Assumptions
- Daily batch files land in S3-compatible object storage.
- Data is append-only (no updates/deletes).
- Most queries filter by `client_id`, often also by `fund_id`, and almost always by a date range.

## 1) Object Storage Layout
I would keep the layout simple and aligned to the most common filters. A good default is date first, then client, and keep files at a healthy size for scan efficiency.

Example prefix:
- `s3://lake/metrics/as_of_date=YYYY-MM-DD/client_id=123/part-*.parquet`

Key choices:
- **Partitioning:** daily `as_of_date` to support pruning, with a `client_id` subfolder to keep hot clients localized.
- **Format:** Parquet (or ORC) for columnar scans and predicate pushdown.
- **File sizing:** target ~128–512 MB to avoid small-file overhead.
- **Late/reprocessed data:** write to a staging prefix and promote via atomic rename or manifest swap. Track `ingestion_date` and `batch_id` in metadata so late files can be reconciled cleanly.

## 2) MPP Table Design
Given the access patterns, I’d favor a range partition on date and hash distribution on `client_id`. If `fund_id` is equally important in most queries, a composite hash can be justified.

My default setup:
- **Partition key:** range on `as_of_date` (daily or monthly depending on operational overhead).
- **Distribution:** hash on `client_id` (or `(client_id, fund_id)` if queries justify it).
- **Sort/clustering:** `(client_id, as_of_date, fund_id)` to speed selective scans and range filters.
- **Key model:** duplicate key for fast ingest (append-only). If dedup is required, a unique key table with a `batch_id` tie-breaker is fine.

## 3) API & Query Design
I would enforce safe defaults at the API layer because MPP systems are great at large scans but still vulnerable to unbounded queries.

Practical rules:
- Require `client_id` and a bounded date range.
- Enforce `limit` and prefer keyset pagination for large result sets.
- Avoid full-table scans by rejecting requests without a date range.
- Push aggregations down to the MPP engine; use materialized views for heavy repeated queries.

## 4) Failure Modes & Operations
These are the issues I’d plan for early:

- **Data skew:** a few large clients can dominate. Mitigate with hash distribution on `(client_id, fund_id)` or hot-client sharding.
- **Partition explosion:** daily partitions plus client sub-partitions can grow fast. Consider monthly partitions or a hot/cold split.
- **Small files:** compact during ingestion and enforce minimum file sizes.
- **Query latency regression:** track query plans, maintain stats, and keep materialized views updated.
- **Cost growth:** tier older data to cheaper storage and consider downsampling for stale periods.

## 5) Scale Thought Experiment (10× in two years)
What breaks first is usually metadata and query planning overhead (too many partitions), followed by latency on wide date ranges and storage costs from small files.

Changes I’d make:
- Move from daily to monthly partitions for colder data while keeping daily partitions for recent data.
- Add rollups (e.g., per client per day) as materialized views.
- Introduce workload management (queues, resource groups).
- Increase parallelism and rebalance hash distribution as data volume grows.
