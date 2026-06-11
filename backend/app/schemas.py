"""定义 FastAPI 请求、响应、引用和工具轨迹的数据结构。"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


class DocumentResponse(BaseModel):
    """描述文档列表接口返回的单条文档信息。"""

    id: int
    file_name: str
    file_type: str
    chunk_count: int
    created_at: datetime

    model_config = {"from_attributes": True}


class Reference(BaseModel):
    """描述 RAG 回答引用的来源、位置、相似度和文本预览。"""

    id: int
    file_name: str
    source: str
    page: int | None = None
    chunk_id: int
    score: float
    text_preview: str


class ToolTrace(BaseModel):
    """描述 Agent 单次工具调用的名称、输入和输出。"""

    tool: str
    input: str
    output: str


class ChatRequest(BaseModel):
    """定义普通 RAG 与 Agent 问答共用的请求参数。"""

    question: str = Field(min_length=1, max_length=10000)
    session_id: int | None = None
    top_k: int | None = Field(default=None, ge=1, le=20)


class ChatResponse(BaseModel):
    """定义问答接口返回的会话、答案、引用和工具轨迹。"""

    session_id: int
    answer: str
    references: list[Reference] = []
    tool_trace: list[ToolTrace] = []


class SessionResponse(BaseModel):
    """描述历史会话列表中的基础信息。"""

    id: int
    title: str
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class MessageResponse(BaseModel):
    """描述历史会话中的单条消息及其附加数据。"""

    id: int
    session_id: int
    role: str
    content: str
    references: list[dict[str, Any]]
    tool_trace: list[dict[str, Any]]
    created_at: datetime


class ToolTestRequest(BaseModel):
    """定义手动测试指定工具时允许的工具名称和输入。"""

    tool: Literal["calculator", "current_time", "knowledge_base_search"]
    input: str
