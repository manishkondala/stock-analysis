"""Chatbot endpoint — Claude Opus 4.7 with tool use over our stock data."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.core import db
from app.services import chatbot

router = APIRouter(prefix="/api/chat", tags=["chat"])


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=4000)
    sessionId: str | None = None
    contextHint: str | None = Field(default=None, max_length=500)


@router.post("")
def send(req: ChatRequest):
    try:
        return chatbot.chat(
            user_message=req.message,
            session_id=req.sessionId,
            context_hint=req.contextHint,
        )
    except chatbot.ChatbotUnavailable as e:
        raise HTTPException(status_code=503, detail=str(e))


@router.get("/sessions/{session_id}")
def get_session(session_id: str):
    if not db.session_exists(session_id):
        raise HTTPException(status_code=404, detail="Session not found")
    return {
        "sessionId": session_id,
        "messages": db.list_messages(session_id),
    }


@router.get("/sessions")
def list_sessions():
    return {"sessions": db.list_sessions()}


@router.get("/health")
def health():
    """Tells the frontend whether the chatbot is configured (API key present)."""
    import os
    return {"available": bool(os.environ.get("ANTHROPIC_API_KEY"))}
