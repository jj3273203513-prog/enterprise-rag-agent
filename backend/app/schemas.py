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


class DocumentUpdateRequest(BaseModel):
    """定义上传文档显示名称更新请求。"""

    file_name: str = Field(min_length=1, max_length=255)


class Reference(BaseModel):
    """描述 RAG 回答引用的来源、位置、相似度和文本预览。"""

    id: int
    file_name: str
    source: str
    page: int | None = None
    chunk_id: int
    score: float
    text_preview: str
    item_type: Literal["file", "text", "image", "secret"] = "file"
    knowledge_item_id: int | None = None
    title: str | None = None
    note: str | None = None
    tags: list[str] = []
    preview_url: str | None = None
    is_sensitive: bool = False
    masked: bool = False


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


class TextMemoryRequest(BaseModel):
    """定义普通文字记忆入库请求。"""

    title: str = Field(min_length=1, max_length=255)
    content: str = Field(min_length=1, max_length=100000)
    tags: list[str] = []
    is_sensitive: bool = False


class SecretMemoryRequest(BaseModel):
    """定义敏感记忆加密入库请求。"""

    title: str = Field(min_length=1, max_length=255)
    secret_content: str = Field(min_length=1, max_length=100000)
    note: str = Field(default="", max_length=10000)
    tags: list[str] = []
    secret_hint: str | None = Field(default=None, max_length=255)


class MemoryCreateResponse(BaseModel):
    """描述知识条目成功入库后的基础信息。"""

    id: int
    item_type: Literal["text", "image", "secret"]
    title: str
    preview_url: str | None = None
    message: str


class MemoryItemResponse(BaseModel):
    """描述知识库总览中的文字、图片或敏感条目。"""

    id: int
    item_type: Literal["text", "image", "secret"]
    title: str
    content_text: str | None = None
    note: str
    tags: list[str] = []
    source_type: str
    preview_url: str | None = None
    mime_type: str | None = None
    size_bytes: int | None = None
    is_sensitive: bool
    masked: bool
    secret_hint: str | None = None
    created_at: datetime
    updated_at: datetime


class MemoryUpdateRequest(BaseModel):
    """定义知识条目编辑请求，条目类型和图片文件不可通过此接口改变。"""

    title: str = Field(min_length=1, max_length=255)
    content: str | None = Field(default=None, max_length=100000)
    note: str = Field(default="", max_length=10000)
    tags: list[str] = []
    secret_hint: str | None = Field(default=None, max_length=255)
    secret_content: str | None = Field(default=None, max_length=100000)


class MemorySearchResult(BaseModel):
    """描述统一搜索中的文件、文字、图片或敏感结果。"""

    id: str
    item_type: Literal["file", "text", "image", "secret"]
    title: str
    snippet: str
    note: str | None = None
    preview_url: str | None = None
    tags: list[str] = []
    score: float
    created_at: datetime | None = None
    is_sensitive: bool = False
    masked: bool = False


class SecretRevealResponse(BaseModel):
    """描述用户确认后返回的敏感记忆明文。"""

    id: int
    title: str
    secret_content: str
