"""Counts from the app's own database for the Statistics page: one user's documents and chats."""
from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, List, Optional

from app.dependencies import DatabasePool

# Days shown in the "questions per day" chart, today included
ACTIVITY_DAYS = 14


@dataclass
class UsageStats:
    documents: int = 0
    indexed_documents: int = 0
    chunks: int = 0
    storage_bytes: int = 0
    chats: int = 0
    questions: int = 0
    # assistant answers by status: complete | stopped | error | generating
    answers_by_status: Dict[str, int] = field(default_factory=dict)
    avg_answer_seconds: Optional[float] = None
    last_question_at: Optional[datetime] = None
    # (day, questions) for the last ACTIVITY_DAYS days, oldest first, days without questions included
    questions_per_day: List[tuple] = field(default_factory=list)


def for_user(db_pool: DatabasePool, user_id: int, tz: str = "UTC") -> UsageStats:
    """tz: an IANA time zone name (checked by the caller); days in the activity chart are days there."""
    stats = UsageStats()
    conn = db_pool.get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT COUNT(*),
                       COUNT(*) FILTER (WHERE c.n > 0),
                       COALESCE(SUM(c.n), 0),
                       COALESCE(SUM(d.size_bytes), 0)
                FROM documents d
                LEFT JOIN LATERAL (SELECT COUNT(*) AS n FROM document_chunks WHERE document_id = d.id) c ON TRUE
                WHERE d.user_id = %s
                """,
                (user_id,),
            )
            stats.documents, stats.indexed_documents, stats.chunks, stats.storage_bytes = (int(v) for v in cur.fetchone())

            cur.execute("SELECT COUNT(*) FROM chat_sessions WHERE user_id = %s", (user_id,))
            stats.chats = int(cur.fetchone()[0])

            cur.execute(
                "SELECT COUNT(*), MAX(created_at) FROM chat_messages WHERE user_id = %s AND role = 'user'",
                (user_id,),
            )
            stats.questions, stats.last_question_at = cur.fetchone()

            # An answer row is created when the question is asked and updated when it finishes,
            # so updated_at - created_at is how long the answer took
            cur.execute(
                """
                SELECT status, COUNT(*),
                       AVG(EXTRACT(EPOCH FROM (updated_at - created_at))) FILTER (WHERE status = 'complete')
                FROM chat_messages
                WHERE user_id = %s AND role = 'assistant'
                GROUP BY status
                """,
                (user_id,),
            )
            for status, count, avg_seconds in cur.fetchall():
                stats.answers_by_status[status] = int(count)
                if avg_seconds is not None:
                    stats.avg_answer_seconds = round(float(avg_seconds), 1)

            cur.execute(
                """
                WITH today AS (SELECT (now() AT TIME ZONE %(tz)s)::date AS d)
                SELECT day::date, COUNT(m.id)
                FROM today, generate_series(today.d - %(back)s, today.d, interval '1 day') AS day
                LEFT JOIN chat_messages m
                       ON m.user_id = %(user_id)s AND m.role = 'user'
                      AND (m.created_at AT TIME ZONE %(tz)s)::date = day::date
                GROUP BY day
                ORDER BY day
                """,
                {"tz": tz, "back": ACTIVITY_DAYS - 1, "user_id": user_id},
            )
            stats.questions_per_day = [(day, int(n)) for day, n in cur.fetchall()]
        return stats
    finally:
        db_pool.release_connection(conn)
