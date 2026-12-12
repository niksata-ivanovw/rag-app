from fastapi import APIRouter, Depends, HTTPException, status

from app.dependencies import DatabasePool, get_db_pool
from app.schemas.query import (
    ChatHistoryMessage,
    ChatHistoryResponse,
    ChatSessionCreate,
    ChatSessionItem,
    ChatSessionListResponse,
    ChatSessionRename,
    ChatSessionScope,
)
from app.security import get_current_user_id
from app.services import chat_history

router = APIRouter(prefix="/sessions", tags=["Chats"])

NOT_FOUND = {404: {"description": "No such chat (or it belongs to another account)"}}


def _not_found() -> HTTPException:
    return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Chat not found.")


def _item(s: chat_history.ChatSession) -> ChatSessionItem:
    return ChatSessionItem(
        id=s.id, title=s.title, created_at=s.created_at, updated_at=s.updated_at,
        document_ids=s.document_ids, message_count=s.message_count
    )


@router.get("", response_model=ChatSessionListResponse, summary="List the current user's chats, newest first")
def list_sessions(
        user_id: int = Depends(get_current_user_id),
        db_pool: DatabasePool = Depends(get_db_pool),
):
    return ChatSessionListResponse(sessions=[_item(s) for s in chat_history.list_sessions(db_pool, user_id)])


@router.post("", response_model=ChatSessionItem, status_code=status.HTTP_201_CREATED, summary="Start a new chat")
def create_session(
        body: ChatSessionCreate = ChatSessionCreate(),
        user_id: int = Depends(get_current_user_id),
        db_pool: DatabasePool = Depends(get_db_pool),
):
    """A new, empty chat. It searches the same documents as all the other chats of the account."""
    return _item(chat_history.create_session(db_pool, user_id, body.title, body.document_ids))


@router.delete("", status_code=status.HTTP_204_NO_CONTENT, summary="Delete all of the current user's chats")
def delete_all_sessions(
        user_id: int = Depends(get_current_user_id),
        db_pool: DatabasePool = Depends(get_db_pool),
):
    """Every chat with its messages. The documents are not touched."""
    chat_history.delete_all_sessions(db_pool, user_id)


@router.get("/{session_id}/messages", response_model=ChatHistoryResponse, responses=NOT_FOUND,
            summary="The messages of one chat, oldest first")
def get_session_messages(
        session_id: int,
        user_id: int = Depends(get_current_user_id),
        db_pool: DatabasePool = Depends(get_db_pool),
):
    try:
        messages = chat_history.get_messages(db_pool, user_id, session_id)
    except chat_history.SessionNotFoundError:
        raise _not_found()
    return ChatHistoryResponse(
        messages=[
            ChatHistoryMessage(
                id=m.id,
                role=m.role,
                content=m.content,
                created_at=m.created_at,
                document_ids=m.scope,
                target_files=m.target_files,
                sources=m.sources,
                status=m.status,
                error=m.error,
            )
            for m in messages
        ]
    )


@router.patch("/{session_id}", response_model=ChatSessionItem, responses=NOT_FOUND, summary="Rename a chat")
def rename_session(
        session_id: int,
        body: ChatSessionRename,
        user_id: int = Depends(get_current_user_id),
        db_pool: DatabasePool = Depends(get_db_pool),
):
    try:
        return _item(chat_history.rename_session(db_pool, user_id, session_id, body.title))
    except chat_history.SessionNotFoundError:
        raise _not_found()


@router.put("/{session_id}/scope", response_model=ChatSessionScope, responses=NOT_FOUND,
            summary="Set the documents a chat searches in")
def set_session_scope(
        session_id: int,
        body: ChatSessionScope,
        user_id: int = Depends(get_current_user_id),
        db_pool: DatabasePool = Depends(get_db_pool),
):
    """Each chat has its own scope. null or an empty list = all of the user's documents."""
    try:
        scope = chat_history.set_scope(db_pool, user_id, session_id, body.document_ids)
    except chat_history.SessionNotFoundError:
        raise _not_found()
    return ChatSessionScope(document_ids=scope)


@router.delete("/{session_id}", status_code=status.HTTP_204_NO_CONTENT, responses=NOT_FOUND,
               summary="Delete a chat with all its messages")
def delete_session(
        session_id: int,
        user_id: int = Depends(get_current_user_id),
        db_pool: DatabasePool = Depends(get_db_pool),
):
    """The account's documents are not touched."""
    try:
        chat_history.delete_session(db_pool, user_id, session_id)
    except chat_history.SessionNotFoundError:
        raise _not_found()
