from datetime import date, datetime
from typing import Dict, List, Optional

from pydantic import BaseModel


class DayCount(BaseModel):
    day: date
    count: int


class UsageStatsResponse(BaseModel):
    """From the app's database, only the current user's records."""
    documents: int
    indexed_documents: int
    chunks: int
    storage_bytes: int
    chats: int
    questions: int
    answers_by_status: Dict[str, int]
    avg_answer_seconds: Optional[float]
    last_question_at: Optional[datetime]
    questions_per_day: List[DayCount]


class EvalRunItem(BaseModel):
    run_id: str
    name: str
    status: str
    complete: bool
    start_time: datetime
    duration_seconds: Optional[float]
    metrics: Dict[str, float]
    params: Dict[str, str]
    url: str


class EvalStatsResponse(BaseModel):
    """MLflow evaluation runs; the same for every user (they come from the eval accounts)."""
    available: bool
    tracking_uri: str
    experiment: str
    ui_url: str
    error_code: Optional[str]
    error: Optional[str]
    experiment_id: Optional[str]
    runs: List[EvalRunItem]


class StatisticsResponse(BaseModel):
    usage: UsageStatsResponse
    evaluation: EvalStatsResponse
