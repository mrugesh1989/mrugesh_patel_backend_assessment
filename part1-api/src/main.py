from __future__ import annotations

from datetime import date, timedelta
from random import Random
from typing import List, Optional

from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel

app = FastAPI(title="Mock Metrics API", version="1.0.0")

# -------------------------
# Data model and mock data
# -------------------------


# MetricRecord is the data model for a single metric record
class MetricRecord(BaseModel):
    id: int
    client_id: int
    fund_id: Optional[int]
    as_of_date: date
    metric_name: str
    metric_value: float


# MetricsResponse is the response model for the metrics API
class MetricsResponse(BaseModel):
    data: List[MetricRecord]
    total_count: int
    sum_metric_value: float
    limit: int
    offset: int
    start_date: date
    end_date: date


RNG = Random(42)

# METRIC_NAMES is a list of metric names - Assumptions: There are 5 metrics
METRIC_NAMES = ["aum", "nav", "return", "volatility", "cash_flow"]


# DataState is a class to store the dataset and derived defaults values for default start and end dates
class DataState:
    """Container for in-memory dataset and derived defaults."""

    def __init__(self) -> None:
        self.dataset: List[MetricRecord] = []
        self.max_date: Optional[date] = None
        self.default_start: Optional[date] = None
        self.default_end: Optional[date] = None

    def update(self, records: List[MetricRecord]) -> None:
        if not records:
            raise ValueError("records must be non-empty")
        self.dataset = records
        self.max_date = max(record.as_of_date for record in records)
        self.default_start = self.max_date - timedelta(days=90)
        self.default_end = self.max_date


# generate_mock_data is a function to generate a deterministic list of mock metric records
def generate_mock_data(num_records: int = 5000) -> List[MetricRecord]:
    """Generate a deterministic list of mock metric records."""
    try:
        if num_records < 1:
            raise ValueError("num_records must be >= 1")
        today = date.today()
        records: List[MetricRecord] = []
        for idx in range(1, num_records + 1):
            client_id = RNG.randint(1, 25)
            fund_id = RNG.choice([None] + list(range(1, 60)))
            as_of_date = today - timedelta(days=RNG.randint(0, 365))
            metric_name = RNG.choice(METRIC_NAMES)
            metric_value = round(RNG.uniform(0, 1_000_000), 2)
            records.append(
                MetricRecord(
                    id=idx,
                    client_id=client_id,
                    fund_id=fund_id,
                    as_of_date=as_of_date,
                    metric_name=metric_name,
                    metric_value=metric_value,
                )
            )
        return records
    except Exception as exc:
        raise ValueError(f"Failed to generate mock data: {exc}") from exc


# STATE is a global instance of DataState to store the dataset and derived defaults values for default start and end dates
STATE = DataState()


# -------------------------
# API
# -------------------------


# health is a simple health check endpoint
@app.get("/health")
def health() -> dict:
    """Simple health check endpoint."""
    try:
        return {"status": "ok"}
    except Exception as exc:  # pragma: no cover - defensive guard
        raise HTTPException(status_code=500, detail=str(exc)) from exc


# create_mock_data is a POST endpoint to generate and replace the in-memory mock dataset
@app.post("/metrics/mock-data", response_model=dict)
def create_mock_data(
    num_records: int = Query(5000, ge=1, le=100000, description="Number of records"),
) -> dict:
    """Generate and replace the in-memory mock dataset."""
    try:
        records = generate_mock_data(num_records=num_records)
        STATE.update(records)
        return {"status": "ok", "records": len(STATE.dataset)}
    except Exception as exc:  # pragma: no cover - defensive guard
        raise HTTPException(status_code=500, detail=str(exc)) from exc


# get_sample_metrics is a GET endpoint to return a sample of the mock dataset for Swagger inspection
@app.get("/metrics/sample", response_model=List[MetricRecord])
def get_sample_metrics(limit: int = Query(100, ge=1, le=200)) -> List[MetricRecord]:
    """Return a sample of the mock dataset for Swagger inspection."""
    try:
        if not STATE.dataset:
            raise HTTPException(
                status_code=400,
                detail="Mock dataset is empty. Call /metrics/mock-data first.",
            )
        return STATE.dataset[:limit]
    except Exception as exc:  # pragma: no cover - defensive guard
        raise HTTPException(status_code=500, detail=str(exc)) from exc


# get_metrics is a GET endpoint to return filtered metrics with aggregates and pagination
@app.get("/metrics", response_model=MetricsResponse)
def get_metrics(
    client_id: int = Query(..., description="Client identifier"),
    fund_id: Optional[int] = Query(None, description="Fund identifier"),
    start_date: Optional[date] = Query(None, description="Start date (YYYY-MM-DD)"),
    end_date: Optional[date] = Query(None, description="End date (YYYY-MM-DD)"),
    limit: int = Query(100, ge=1, le=500, description="Page size (max 500)"),
    offset: int = Query(0, ge=0, description="Page offset"),
) -> MetricsResponse:
    """Return filtered metrics with aggregates and pagination."""
    try:
        if (
            not STATE.dataset
            or STATE.default_start is None
            or STATE.default_end is None
        ):
            raise HTTPException(
                status_code=400,
                detail="Mock dataset is empty. Call /metrics/mock-data first.",
            )
        if (start_date is None) ^ (end_date is None):
            raise HTTPException(
                status_code=400,
                detail="start_date and end_date must be provided together",
            )

        effective_start = start_date or STATE.default_start
        effective_end = end_date or STATE.default_end

        if effective_end < effective_start:
            raise HTTPException(
                status_code=400, detail="end_date must be >= start_date"
            )

        filtered = [
            record
            for record in STATE.dataset
            if record.client_id == client_id
            and (fund_id is None or record.fund_id == fund_id)
            and effective_start <= record.as_of_date <= effective_end
        ]

        total_count = len(filtered)
        sum_metric_value = round(sum(record.metric_value for record in filtered), 2)

        paged = filtered[offset : offset + limit]

        return MetricsResponse(
            data=paged,
            total_count=total_count,
            sum_metric_value=sum_metric_value,
            limit=limit,
            offset=offset,
            start_date=effective_start,
            end_date=effective_end,
        )
    except HTTPException:
        raise
    except Exception as exc:  # pragma: no cover - defensive guard
        raise HTTPException(status_code=500, detail=str(exc)) from exc
