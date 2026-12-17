"""
app/api/routes/sessions.py
──────────────────────────
Chat session history management endpoints for external apps.

Endpoints:
  GET    /api/v1/sessions              — List all active conversation sessions
  GET    /api/v1/sessions/{session_id} — Retrieve chronological messages for a session
  DELETE /api/v1/sessions/{session_id} — Delete all messages in a session
"""

import json
import logging
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.database.models import ChatMessage
from app.database.session import get_db

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/sessions", tags=["sessions"])


def _serialize_message(msg: ChatMessage) -> dict[str, Any]:
    """Convert a ChatMessage row to a clean API dict, unpacking assistant JSON if present."""
    content = msg.content
    metadata: dict[str, Any] = {}

    if msg.role == "assistant":
        try:
            parsed = json.loads(msg.content)
            if isinstance(parsed, dict) and "answer" in parsed:
                content = parsed["answer"]
                metadata = {
                    k: v
                    for k, v in parsed.items()
                    if k != "answer"
                }
        except Exception:
            pass

    return {
        "id": msg.id,
        "role": msg.role,
        "content": content,
        "metadata": metadata,
        "created_at": msg.created_at.isoformat() if msg.created_at else None,
    }


@router.get(
    "",
    status_code=status.HTTP_200_OK,
    summary="List conversation sessions",
)
def list_sessions(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    """
    List conversation sessions ordered by most recent activity.
    """
    total = db.query(func.count(func.distinct(ChatMessage.session_id))).scalar() or 0

    rows = (
        db.query(
            ChatMessage.session_id,
            func.count(ChatMessage.id).label("message_count"),
            func.min(ChatMessage.created_at).label("created_at"),
            func.max(ChatMessage.created_at).label("last_active_at"),
        )
        .group_by(ChatMessage.session_id)
        .order_by(func.max(ChatMessage.created_at).desc())
        .offset(offset)
        .limit(limit)
        .all()
    )

    return {
        "total": total,
        "limit": limit,
        "offset": offset,
        "sessions": [
            {
                "session_id": r.session_id,
                "message_count": r.message_count,
                "created_at": r.created_at.isoformat() if r.created_at else None,
                "last_active_at": r.last_active_at.isoformat() if r.last_active_at else None,
            }
            for r in rows
        ],
    }


@router.get(
    "/{session_id}",
    status_code=status.HTTP_200_OK,
    summary="Get conversation history for a session",
)
def get_session_messages(
    session_id: str,
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
):
    """
    Return messages for a given `session_id` in chronological order.
    """
    total = (
        db.query(func.count(ChatMessage.id))
        .filter(ChatMessage.session_id == session_id)
        .scalar()
        or 0
    )
    if total == 0:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Session '{session_id}' not found.",
        )

    messages = (
        db.query(ChatMessage)
        .filter(ChatMessage.session_id == session_id)
        .order_by(ChatMessage.created_at.desc(), ChatMessage.id.desc())
        .limit(limit)
        .all()
    )
    messages = list(reversed(messages))

    return {
        "session_id": session_id,
        "total": total,
        "returned": len(messages),
        "messages": [_serialize_message(m) for m in messages],
    }


@router.delete(
    "/{session_id}",
    status_code=status.HTTP_200_OK,
    summary="Clear conversation history for a session",
)
def delete_session(
    session_id: str,
    db: Session = Depends(get_db),
):
    """
    Permanently delete all stored messages for `session_id`.
    """
    deleted = (
        db.query(ChatMessage)
        .filter(ChatMessage.session_id == session_id)
        .delete(synchronize_session=False)
    )
    db.commit()

    if deleted == 0:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Session '{session_id}' not found.",
        )

    logger.info(f"[SESSIONS] Cleared session '{session_id}' ({deleted} messages deleted).")
    return {
        "message": f"Session '{session_id}' cleared.",
        "session_id": session_id,
        "deleted_messages": deleted,
    }
