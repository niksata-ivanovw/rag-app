"""
Persistent chat history: an account has many chats (`chat_sessions`), each with its own
messages in `chat_messages`. Documents are not part of a chat: all chats of an account search the
same documents.

A question is a "turn": start_turn() saves the question plus an empty assistant message in
status 'generating' and returns the earlier history of that chat for the chat engine; finish_turn()
fills in the answer when generation ends (complete, stopped by the user, or failed).

Every function that takes a session_id also takes the user_id and only sees chats of that user, so
one user can't read, write or delete another user's chat (SessionNotFoundError, answered with 404).
"""
from dataclasses import dataclass
from datetime import datetime
from typing import List, Optional, Sequence

import psycopg2.errors
import psycopg2.extras
from llama_index.core.llms import ChatMessage, MessageRole

from app.dependencies import DatabasePool
from app.services.chat_service import SCOPE_KEY, scope_of

# Messages loaded into the engine's memory; ChatMemoryBuffer trims them further by tokens
HISTORY_FOR_ENGINE = 60
# How many messages the UI gets
HISTORY_FOR_UI = 500
# A 'generating' answer older than this was left behind by a crash or restart: it no longer blocks new questions
STALE_GENERATING = "10 minutes"


# Title of a new chat until its first question names it (must match the default in migration 0004)
DEFAULT_TITLE = "Нов чат"
TITLE_MAX_LENGTH = 60


class ChatBusyError(Exception):
    """Another answer for this user is still being generated (e.g. in another tab or chat)."""


class SessionNotFoundError(Exception):
    """The chat doesn't exist or belongs to another user."""


@dataclass
class Turn:
    user_message_id: int
    assistant_message_id: int
    # Earlier conversation for the chat engine, oldest first, with the document scope of each message
    history: List[ChatMessage]


@dataclass
class ChatSession:
    id: int
    title: str
    created_at: datetime
    updated_at: datetime
    # Documents the chat searches in; None = all of the user's documents
    document_ids: Optional[List[int]] = None
    message_count: int = 0


@dataclass
class StoredMessage:
    id: int
    role: str
    content: str
    scope: Optional[List[int]]
    target_files: List[str]
    sources: List[dict]
    status: str
    error: Optional[str]
    created_at: datetime


def start_turn(
    db_pool: DatabasePool,
    user_id: int,
    session_id: int,
    question: str,
    document_ids: Optional[Sequence[int]],
    regenerate: bool = False,
) -> Turn:
    """
    Raises SessionNotFoundError if the chat isn't this user's, and ChatBusyError if an answer is
    already being generated for this user (in any of their chats).
    With regenerate, the last question (and its answer) of the chat is replaced by this new turn.
    """
    scope = scope_of(document_ids)
    conn = db_pool.get_connection()
    try:
        with conn.cursor() as cur:
            # Locks the chat row, so deleting the chat can't happen in the middle of this turn
            cur.execute(
                "SELECT title FROM chat_sessions WHERE id = %s AND user_id = %s FOR UPDATE",
                (session_id, user_id),
            )
            row = cur.fetchone()
            if row is None:
                raise SessionNotFoundError()
            current_title = row[0]

            # Answers stuck in 'generating' after a crash would otherwise block the user forever
            cur.execute(
                f"""
                UPDATE chat_messages
                SET status = 'error', error = 'Generation was interrupted.', updated_at = now()
                WHERE user_id = %s AND status = 'generating' AND updated_at < now() - interval '{STALE_GENERATING}'
                """,
                (user_id,),
            )

            if regenerate:
                _delete_last_turn(cur, session_id, question)

            history = _load_engine_history(cur, session_id)

            cur.execute(
                """
                INSERT INTO chat_messages (user_id, session_id, role, content, scope, target_files)
                VALUES (
                    %(user_id)s, %(session_id)s, 'user', %(question)s, %(scope)s::bigint[],
                    COALESCE((SELECT array_agg(filename ORDER BY filename) FROM documents
                              WHERE user_id = %(user_id)s AND id = ANY(%(scope)s::bigint[])), '{}')
                )
                RETURNING id
                """,
                {"user_id": user_id, "session_id": session_id, "question": question, "scope": scope},
            )
            user_message_id = cur.fetchone()[0]
            try:
                cur.execute(
                    """
                    INSERT INTO chat_messages (user_id, session_id, role, scope, status)
                    VALUES (%s, %s, 'assistant', %s::bigint[], 'generating')
                    RETURNING id
                    """,
                    (user_id, session_id, scope),
                )
            except psycopg2.errors.UniqueViolation as e:
                raise ChatBusyError() from e
            assistant_message_id = cur.fetchone()[0]

            # A new chat is named after its first question; every question moves the chat up in the list
            cur.execute(
                "UPDATE chat_sessions SET title = %s, updated_at = now() WHERE id = %s",
                (_title_from(question) if current_title == DEFAULT_TITLE else current_title, session_id),
            )
        conn.commit()
        return Turn(user_message_id, assistant_message_id, history)
    except Exception:
        conn.rollback()  # also undoes the regenerate delete if the user turned out to be busy
        raise
    finally:
        db_pool.release_connection(conn)


def _title_from(question: str) -> str:
    text = " ".join(question.split())
    return text if len(text) <= TITLE_MAX_LENGTH else text[: TITLE_MAX_LENGTH - 1].rstrip() + "…"


def _delete_last_turn(cur, session_id: int, question: str) -> None:
    """Deletes the last question of the chat if it is `question`, together with the answer after it."""
    cur.execute(
        "SELECT id, role, content, status FROM chat_messages WHERE session_id = %s ORDER BY id DESC LIMIT 2",
        (session_id,),
    )
    last = cur.fetchall()  # newest first
    if any(status == "generating" for *_, status in last):
        raise ChatBusyError()
    if len(last) == 2 and last[0][1] == "assistant" and last[1][1] == "user" and last[1][2].strip() == question.strip():
        cur.execute("DELETE FROM chat_messages WHERE id IN (%s, %s)", (last[0][0], last[1][0]))
    elif last and last[0][1] == "user" and last[0][2].strip() == question.strip():
        cur.execute("DELETE FROM chat_messages WHERE id = %s", (last[0][0],))


def _load_engine_history(cur, session_id: int) -> List[ChatMessage]:
    # Failed answers only hold an error text, so they are left out; their questions stay
    cur.execute(
        """
        SELECT role, content, scope FROM (
            SELECT id, role, content, scope FROM chat_messages
            WHERE session_id = %s
              AND (role = 'user' OR (status IN ('complete', 'stopped') AND content <> ''))
            ORDER BY id DESC
            LIMIT %s
        ) recent
        ORDER BY id
        """,
        (session_id, HISTORY_FOR_ENGINE),
    )
    return [
        ChatMessage(
            role=MessageRole.USER if role == "user" else MessageRole.ASSISTANT,
            content=content,
            additional_kwargs={SCOPE_KEY: list(scope) if scope else None},
        )
        for role, content, scope in cur.fetchall()
    ]


def finish_turn(
    db_pool: DatabasePool,
    assistant_message_id: int,
    content: str,
    status: str,
    sources: Optional[List[dict]] = None,
    error: Optional[str] = None,
) -> None:
    """Saves the final answer. Does nothing if the chat was cleared in the meantime."""
    conn = db_pool.get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                UPDATE chat_messages
                SET content = %s, status = %s, sources = %s, error = %s, updated_at = now()
                WHERE id = %s AND status = 'generating'
                """,
                (content, status, psycopg2.extras.Json(sources or []), error, assistant_message_id),
            )
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        db_pool.release_connection(conn)


def get_messages(
    db_pool: DatabasePool, user_id: int, session_id: int, limit: int = HISTORY_FOR_UI
) -> List[StoredMessage]:
    """Raises SessionNotFoundError if the chat isn't this user's."""
    conn = db_pool.get_connection()
    try:
        with conn.cursor() as cur:
            _require_session(cur, user_id, session_id)
            cur.execute(
                """
                SELECT id, role, content, scope, target_files, sources, status, error, created_at FROM (
                    SELECT * FROM chat_messages WHERE session_id = %s ORDER BY id DESC LIMIT %s
                ) recent
                ORDER BY id
                """,
                (session_id, limit),
            )
            return [
                StoredMessage(
                    id=r[0], role=r[1], content=r[2], scope=list(r[3]) if r[3] else None,
                    target_files=list(r[4] or []), sources=r[5] or [], status=r[6], error=r[7], created_at=r[8],
                )
                for r in cur.fetchall()
            ]
    finally:
        db_pool.release_connection(conn)


def _require_session(cur, user_id: int, session_id: int) -> None:
    cur.execute("SELECT 1 FROM chat_sessions WHERE id = %s AND user_id = %s", (session_id, user_id))
    if cur.fetchone() is None:
        raise SessionNotFoundError()


# --- the chats themselves ---------------------------------------------------------------------------------

_SESSION_COLUMNS = "s.id, s.title, s.created_at, s.updated_at, s.document_ids"


def create_session(
    db_pool: DatabasePool, user_id: int, title: Optional[str] = None, document_ids: Optional[Sequence[int]] = None
) -> ChatSession:
    title = " ".join((title or "").split())[:TITLE_MAX_LENGTH] or DEFAULT_TITLE
    conn = db_pool.get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO chat_sessions (user_id, title, document_ids) VALUES (%s, %s, %s::bigint[])
                RETURNING id, title, created_at, updated_at, document_ids
                """,
                (user_id, title, scope_of(document_ids)),
            )
            row = cur.fetchone()
        conn.commit()
        return ChatSession(*row)
    except Exception:
        conn.rollback()
        raise
    finally:
        db_pool.release_connection(conn)


def list_sessions(db_pool: DatabasePool, user_id: int) -> List[ChatSession]:
    """The user's chats, most recently used first."""
    conn = db_pool.get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                f"""
                SELECT {_SESSION_COLUMNS}, COUNT(m.id) AS message_count
                FROM chat_sessions s
                LEFT JOIN chat_messages m ON m.session_id = s.id
                WHERE s.user_id = %s
                GROUP BY s.id
                ORDER BY s.updated_at DESC, s.id DESC
                """,
                (user_id,),
            )
            return [ChatSession(*row) for row in cur.fetchall()]
    finally:
        db_pool.release_connection(conn)


def rename_session(db_pool: DatabasePool, user_id: int, session_id: int, title: str) -> ChatSession:
    """Raises SessionNotFoundError if the chat isn't this user's. Doesn't change the order of the list."""
    title = " ".join(title.split())[:TITLE_MAX_LENGTH]
    conn = db_pool.get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                UPDATE chat_sessions SET title = %s
                WHERE id = %s AND user_id = %s
                RETURNING id, title, created_at, updated_at, document_ids,
                          (SELECT COUNT(*) FROM chat_messages WHERE session_id = chat_sessions.id)
                """,
                (title, session_id, user_id),
            )
            row = cur.fetchone()
        if row is None:
            conn.rollback()
            raise SessionNotFoundError()
        conn.commit()
        return ChatSession(*row)
    except SessionNotFoundError:
        raise
    except Exception:
        conn.rollback()
        raise
    finally:
        db_pool.release_connection(conn)


def set_scope(db_pool: DatabasePool, user_id: int, session_id: int, document_ids: Optional[Sequence[int]]) -> Optional[List[int]]:
    """Sets the documents the chat searches in (None or empty = all). Raises SessionNotFoundError if it isn't this user's.
    Doesn't change the order of the chat list."""
    scope = scope_of(document_ids)
    conn = db_pool.get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE chat_sessions SET document_ids = %s::bigint[] WHERE id = %s AND user_id = %s",
                (scope, session_id, user_id),
            )
            found = cur.rowcount
        if found == 0:
            conn.rollback()
            raise SessionNotFoundError()
        conn.commit()
        return scope
    except SessionNotFoundError:
        raise
    except Exception:
        conn.rollback()
        raise
    finally:
        db_pool.release_connection(conn)


def delete_session(db_pool: DatabasePool, user_id: int, session_id: int) -> None:
    """Deletes the chat with all its messages. Raises SessionNotFoundError if it isn't this user's."""
    conn = db_pool.get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM chat_sessions WHERE id = %s AND user_id = %s", (session_id, user_id))
            deleted = cur.rowcount
        if deleted == 0:
            conn.rollback()
            raise SessionNotFoundError()
        conn.commit()
    except SessionNotFoundError:
        raise
    except Exception:
        conn.rollback()
        raise
    finally:
        db_pool.release_connection(conn)


def delete_all_sessions(db_pool: DatabasePool, user_id: int) -> int:
    """Deletes all chats of the user with their messages; returns how many chats there were."""
    conn = db_pool.get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM chat_sessions WHERE user_id = %s", (user_id,))
            deleted = cur.rowcount
        conn.commit()
        return deleted
    except Exception:
        conn.rollback()
        raise
    finally:
        db_pool.release_connection(conn)
