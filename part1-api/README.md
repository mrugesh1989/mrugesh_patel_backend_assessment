# Part 1 – Mock Metrics API (FastAPI)

## Summary
This project exposes a small analytical API over an in-memory dataset, with filtering, aggregation, and pagination to simulate a read layer on top of an analytical database.

## Project details
- A simple FastAPI service that exposes analytical-style metrics over an in-memory dataset.
- Mock data is generated on demand via `POST /metrics/mock-data`, then queried with filters and aggregates.
- Designed to simulate an API layer sitting in front of an analytical database.

## System design (high level)
```
Client (curl / Swagger UI)
        |
        v
 FastAPI service
        |
        v
In-memory mock dataset
```

## Requirements
- Python 3.11+
- Docker (optional)

## Run locally
```bash
cd part1-api
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --app-dir src --host 0.0.0.0 --port 8000 --reload
```

The API is available at:
- http://localhost:8000/metrics
- http://localhost:8000/docs (Swagger UI)

## API details
### Create mock data
- `POST /metrics/mock-data`
- Query params: `num_records` (default 5000, min 1, max 100000)
- Response: `{ "status": "ok", "records": <count> }`

### Get sample data (Swagger-friendly)
- `GET /metrics/sample`
- Query params: `limit` (default 100, min 1, max 200)

### Query metrics
- `GET /metrics`
- Required: `client_id`
- Optional: `fund_id`, `start_date`, `end_date`, `limit`, `offset`
- Returns: data page plus `total_count` and `sum_metric_value`

## Example request
```bash
curl "http://localhost:8000/metrics?client_id=1&start_date=2024-01-01&end_date=2024-03-31&limit=100&offset=0"
```

## Docker
```bash
docker build -t mock-metrics-api .
docker run --rm -p 8000:8000 -e PORT=8000 mock-metrics-api
```

## Makefile shortcuts (docker compose)
```bash
make up
make down
make build
make logs
make ps
make restart
make clean
```

## Notes
- `client_id` is required.
- `fund_id`, `start_date`, and `end_date` are optional.
- If no date range is provided, the API defaults to the last 90 days of the mock dataset.
- `limit` defaults to 100 and is capped at 500 to avoid unbounded queries.
- **Assumption:** `as_of_date` is the record’s reporting date; `start_date` and `end_date` are query filters that include records where `start_date <= as_of_date <= end_date`. To query a single day, set `start_date` and `end_date` to the same date.
- **Aggregations:** After filtering, `total_count` is the number of matching records, and `sum_metric_value` is the sum of `metric_value` across those records.
