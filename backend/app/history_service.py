"""提供聊天会话创建、问答保存、列表查询和消息序列化能力。"""

from __future__ import annotations

import json

from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import ChatMessage, ChatSession, utc_now


def get_or_create_session(db: Session, session_id: int | None, question: str) -> ChatSession:
    """获取已有会话，或根据首个问题创建并返回新会话。"""

    if session_id is not None:
        session = db.get(ChatSession, session_id)
        if session is None:
            raise ValueError(f"会话不存在：{session_id}")
        return session
    title = question.strip().replace("\n", " ")[:40] or "新会话"
    session = ChatSession(title=title)
    db.add(session)
    db.flush()
    return session


def save_exchange(
    db: Session,
    session: ChatSession,
    question: str,
    answer: str,
    references: list[dict],
    tool_trace: list[dict],
) -> None:
    """在同一事务中保存用户问题、助手回答及会话更新时间。"""

    # 用户消息不携带引用；引用和工具轨迹只属于对应的助手回答。
    db.add(
        ChatMessage(
            session_id=session.id,
            role="user",
            content=question,
        )
    )
    db.add(
        ChatMessage(
            session_id=session.id,
            role="assistant",
            content=answer,
            references_json=json.dumps(references, ensure_ascii=False),
            tool_trace_json=json.dumps(tool_trace, ensure_ascii=False),
        )
    )
    session.updated_at = utc_now()
    db.commit()


def list_sessions(db: Session) -> list[ChatSession]:
    """按最近更新时间倒序返回全部聊天会话。"""

    return list(db.scalars(select(ChatSession).order_by(ChatSession.updated_at.desc())).all())


def serialize_messages(session: ChatSession) -> list[dict]:
    """将 ORM 消息转换为 API 结构，并反序列化 JSON 附加字段。"""

    return [
        {
            "id": message.id,
            "session_id": message.session_id,
            "role": message.role,
            "content": message.content,
            "references": json.loads(message.references_json or "[]"),
            "tool_trace": json.loads(message.tool_trace_json or "[]"),
            "created_at": message.created_at,
        }
        for message in session.messages
    ]
