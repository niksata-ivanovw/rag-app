from dataclasses import asdict
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.dependencies import DatabasePool, get_db_pool
from app.schemas.statistics import DayCount, EvalStatsResponse, StatisticsResponse, UsageStatsResponse
from app.security import get_current_user_id
from app.services import mlflow_stats, usage_stats

router = APIRouter(prefix="/statistics", tags=["Statistics"])


@router.get("", response_model=StatisticsResponse, summary="The user's usage from the database and the MLflow evaluation runs")
def get_statistics(
        tz: str = Query("UTC", max_length=64, description="IANA time zone for the per-day counts, e.g. Europe/Sofia"),
        user_id: int = Depends(get_current_user_id),
        db_pool: DatabasePool = Depends(get_db_pool),
):
    try:
        ZoneInfo(tz)
    except (ZoneInfoNotFoundError, ValueError):
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=f"Unknown time zone '{tz}'.")

    usage = usage_stats.for_user(db_pool, user_id, tz)
    usage_dict = asdict(usage)
    usage_dict["questions_per_day"] = [DayCount(day=d, count=n) for d, n in usage.questions_per_day]
    return StatisticsResponse(
        usage=UsageStatsResponse(**usage_dict),
        evaluation=EvalStatsResponse(**asdict(mlflow_stats.load())),
    )
