"""提供普通 RAG 与 Agent 问答接口，并统一保存聊天历史。"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..agent_service import AgentService
from ..database import get_db
from ..history_service import get_or_create_session, save_exchange
from ..rag_service import RAGService
from ..schemas import ChatRequest, ChatResponse


router = APIRouter(prefix="/api/chat", tags=["chat"])


def _run_chat(request: ChatRequest, db: Session, agent: bool) -> ChatResponse:
    """执行指定问答模式，保存完整问答交换并转换异常为 HTTP 响应。"""

    try:
        session = get_or_create_session(db, request.session_id, request.question)
        if agent:
            result = AgentService().answer(request.question, request.top_k)
        else:
            rag_result = RAGService().answer(request.question, request.top_k)
            result = {**rag_result, "tool_trace": []}
        # 只有模型或工具执行成功后才保存问答，避免历史中出现半完成记录。
        save_exchange(
            db,
            session,
            request.question,
            result["answer"],
            result["references"],
            result["tool_trace"],
        )
        return ChatResponse(session_id=session.id, **result)
    except ValueError as exc:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"问答处理失败：{exc}") from exc


@router.post("/rag", response_model=ChatResponse)
def rag_chat(request: ChatRequest, db: Session = Depends(get_db)):
    """执行普通知识库 RAG 问答。"""

    return _run_chat(request, db, agent=False)


@router.post("/agent", response_model=ChatResponse)
def agent_chat(request: ChatRequest, db: Session = Depends(get_db)):
    """执行支持计算器、时间和知识库检索的 Agent 问答。"""

    return _run_chat(request, db, agent=True)
