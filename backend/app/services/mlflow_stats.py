"""
Evaluation runs from MLflow (written by evaluation/run_baseline.py) for the Statistics page.

Reads the tracking store directly, so it works without `mlflow ui` running:
MLFLOW_TRACKING_URI if it is set, else the sqlite file evaluation/mlflow.db. MLflow is imported only here,
on the first request, so the app starts as fast as before.
"""
import logging
import os
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional

logger = logging.getLogger("rag.mlflow_stats")

DEFAULT_DB = Path(__file__).resolve().parents[2] / "evaluation" / "mlflow.db"
EXPERIMENT = os.environ.get("STATS_MLFLOW_EXPERIMENT", "rag-baseline")
# Where the browser opens a run; the address of `mlflow ui`
UI_URL = os.environ.get("MLFLOW_UI_URL", "http://127.0.0.1:5000").rstrip("/")
MAX_RUNS = 50
CACHE_SECONDS = 30

# Run parameters worth showing next to the scores
PARAMS = ("dataset", "dataset_questions", "llm_model", "embedding_model", "judge_model", "reranker", "top_k",
          "chunk_overlap_ratio", "chunk_title_header")


@dataclass
class EvalRun:
    run_id: str
    name: str
    status: str  # FINISHED | FAILED | RUNNING | KILLED
    complete: bool  # run_baseline.py sets the tag only when no answer and no score is missing
    start_time: datetime
    duration_seconds: Optional[float]
    metrics: Dict[str, float]
    params: Dict[str, str]
    url: str


@dataclass
class EvalStats:
    available: bool
    tracking_uri: str
    experiment: str
    ui_url: str
    error_code: Optional[str] = None  # no_database | no_runs | unavailable; the frontend words it
    error: Optional[str] = None  # technical detail for 'unavailable'
    experiment_id: Optional[str] = None
    runs: List[EvalRun] = field(default_factory=list)


_cache: Dict[str, tuple] = {}


def tracking_uri() -> str:
    return os.environ.get("MLFLOW_TRACKING_URI") or f"sqlite:///{DEFAULT_DB}"


def _metric_name(key: str) -> str:
    # mlflow.genai.evaluate logs "correctness/mean"; the page shows "correctness"
    return key[: -len("/mean")] if key.endswith("/mean") else key


def load() -> EvalStats:
    uri = tracking_uri()
    cached = _cache.get(uri)
    if cached and time.monotonic() - cached[0] < CACHE_SECONDS:
        return cached[1]
    stats = _load(uri)
    _cache[uri] = (time.monotonic(), stats)
    return stats


def _load(uri: str) -> EvalStats:
    stats = EvalStats(available=False, tracking_uri=uri, experiment=EXPERIMENT, ui_url=UI_URL)
    if uri.startswith("sqlite:///") and not Path(uri[len("sqlite:///"):]).exists():
        stats.error_code = "no_database"
        return stats
    # A tracking server that is down should fail fast instead of retrying for minutes
    os.environ.setdefault("MLFLOW_HTTP_REQUEST_MAX_RETRIES", "0")
    os.environ.setdefault("MLFLOW_HTTP_REQUEST_TIMEOUT", "5")
    try:
        from mlflow.tracking import MlflowClient

        client = MlflowClient(tracking_uri=uri)
        experiment = client.get_experiment_by_name(EXPERIMENT)
        if experiment is None:
            stats.available = True
            stats.error_code = "no_runs"
            return stats
        runs = client.search_runs([experiment.experiment_id], order_by=["attributes.start_time DESC"], max_results=MAX_RUNS)
    except Exception as e:  # MLflow problems must not break the rest of the page
        logger.warning("Could not read MLflow runs from %s: %s", uri, e)
        stats.error_code = "unavailable"
        stats.error = str(e)
        return stats

    stats.available = True
    stats.experiment_id = experiment.experiment_id
    for r in runs:
        info, data = r.info, r.data
        end = info.end_time
        stats.runs.append(EvalRun(
            run_id=info.run_id,
            name=info.run_name or info.run_id[:8],
            status=info.status,
            complete=data.tags.get("complete") == "true",
            start_time=datetime.fromtimestamp(info.start_time / 1000, tz=timezone.utc),
            duration_seconds=round((end - info.start_time) / 1000, 1) if end else None,
            metrics={_metric_name(k): float(v) for k, v in data.metrics.items()},
            params={k: data.params[k] for k in PARAMS if k in data.params},
            url=f"{UI_URL}/#/experiments/{experiment.experiment_id}/runs/{info.run_id}",
        ))
    return stats
