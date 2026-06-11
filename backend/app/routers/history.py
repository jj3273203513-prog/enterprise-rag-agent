"""提供聊天会话列表、消息详情和会话删除接口。"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..database import get_db
from ..history_service import list_sessions, serialize_messages
from ..models import ChatSession
from ..schemas import MessageResponse, SessionResponse


router = APIRouter(prefix="/api/history", tags=["history"])


@router.get("/sessions", response_model=list[SessionResponse])
def get_sessions(db: Session = Depends(get_db)):
    """返回按最近更新时间排序的会话列表。"""

    return list_sessions(db)


@router.get("/sessions/{session_id}", response_model=list[MessageResponse])
def get_session_messages(session_id: int, db: Session = Depends(get_db)):
    """返回指定会话的全部消息、引用和工具轨迹。"""

    session = db.get(ChatSession, session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="会话不存在")
    return serialize_messages(session)


@router.delete("/sessions/{session_id}")
def delete_session(session_id: int, db: Session = Depends(get_db)):
    """删除指定会话，并通过 ORM 级联删除其消息。"""

    session = db.get(ChatSession, session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="会话不存在")
    db.delete(session)
    db.commit()
    return {"message": "session deleted", "session_id": session_id}
