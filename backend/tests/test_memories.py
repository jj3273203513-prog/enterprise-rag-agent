"""验证文字、图片和敏感记忆的入库、搜索与安全边界。"""

from __future__ import annotations

from typing import Any

import pytest
from cryptography.fernet import Fernet
from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.database import Base
from app.memory_crypto import MemorySecretConfigurationError, get_memory_cipher
from app.memory_service import MemoryService
from app.models import KnowledgeItem
from app.rag_service import LLMClient, RAGService
from app.routers.memories import create_secret_memory
from app.schemas import SecretMemoryRequest
from app.vectorstores import VectorStoreService


class MemoryVectorStore(VectorStoreService):
    """在内存中保存切片，便于检查实际写入向量库的文本。"""

    def __init__(self):
        """初始化空切片列表。"""

        self.chunks: list[dict[str, Any]] = []

    def add_chunks(self, chunks: list[dict[str, Any]]) -> dict[str, Any]:
        """保存切片副本并返回新增数量。"""

        self.chunks.extend(chunks)
        return {"added": len(chunks)}

    def search(self, query: str, top_k: int = 5) -> list[dict[str, Any]]:
        """返回包含查询词的切片，模拟统一向量检索结果。"""

        matches = [
            {"text": item["text"], "metadata": item["metadata"], "score": 0.9}
            for item in self.chunks
            if query.lower() in item["text"].lower()
        ]
        return matches[:top_k]

    def delete_document(self, document_id: int) -> bool:
        """测试存储没有原有文档，始终返回未删除。"""

        return False

    def delete_knowledge_item(self, item_id: int) -> bool:
        """删除指定知识条目的测试切片。"""

        before = len(self.chunks)
        self.chunks = [
            item
            for item in self.chunks
            if item["metadata"].get("knowledge_item_id") != item_id
        ]
        return len(self.chunks) < before

    def update_document_metadata(self, document_id: int, file_name: str) -> bool:
        """测试存储没有上传文档，始终返回未更新。"""

        return False

    def list_stats(self) -> dict[str, Any]:
        """返回测试存储的切片数量。"""

        return {"backend": "memory-test", "chunk_count": len(self.chunks)}


class FailIfCalledLLM(LLMClient):
    """在敏感条目错误进入 Prompt 时立即使测试失败。"""

    def chat(self, system_prompt: str, user_prompt: str) -> str:
        """拒绝任何模型调用。"""

        raise AssertionError("敏感知识条目不应触发 LLM")


@pytest.fixture
def db_session():
    """创建包含全部 ORM 表的内存 SQLite 会话。"""

    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        yield session


@pytest.fixture
def secret_key(monkeypatch):
    """配置临时 Fernet 密钥并清理 Settings 进程缓存。"""

    monkeypatch.setenv("MEMORY_SECRET_KEY", Fernet.generate_key().decode("utf-8"))
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def test_text_memory_ingest(db_session):
    """验证普通文字记忆写入数据库和向量存储。"""

    store = MemoryVectorStore()
    item = MemoryService(db_session, store).create_text(
        "我的座右铭", "我的座右铭是长期主义", ["个人信息", "座右铭"]
    )

    assert item.item_type == "text"
    assert item.content_text == "我的座右铭是长期主义"
    assert store.chunks[0]["metadata"]["knowledge_item_id"] == item.id


def test_text_memory_search(db_session):
    """验证普通文字记忆可以通过统一搜索返回。"""

    store = MemoryVectorStore()
    service = MemoryService(db_session, store)
    service.create_text("我的座右铭", "我的座右铭是长期主义", ["个人信息"])

    results = service.search("长期主义")

    assert results[0]["item_type"] == "text"
    assert results[0]["title"] == "我的座右铭"


def test_image_memory_ingest(db_session):
    """验证图片备注的文件信息和安全描述被正确保存。"""

    store = MemoryVectorStore()
    item = MemoryService(db_session, store).create_image(
        title="阿里云安全组截图",
        note="阿里云服务器控制台的安全组配置",
        tags=["阿里云", "安全组"],
        file_path="C:/tmp/demo.png",
        preview_url="/uploads/images/demo.png",
        mime_type="image/png",
        size_bytes=128,
    )

    assert item.item_type == "image"
    assert item.preview_url == "/uploads/images/demo.png"
    assert "阿里云服务器控制台" in store.chunks[0]["text"]


def test_image_memory_search(db_session):
    """验证图片备注搜索结果包含可访问的预览地址。"""

    store = MemoryVectorStore()
    service = MemoryService(db_session, store)
    service.create_image(
        "阿里云安全组截图",
        "服务器安全组配置",
        ["阿里云"],
        "C:/tmp/demo.png",
        "/uploads/images/demo.png",
        "image/png",
        128,
    )

    results = service.search("安全组")

    assert results[0]["item_type"] == "image"
    assert results[0]["preview_url"] == "/uploads/images/demo.png"


def test_secret_memory_ingest_is_encrypted(db_session, secret_key):
    """验证敏感明文只以 Fernet 密文保存在数据库中。"""

    store = MemoryVectorStore()
    plaintext = "账号：admin，密码：VerySecret123"
    item = MemoryService(db_session, store).create_secret(
        "阿里云服务器账号",
        plaintext,
        "服务器登录信息",
        ["服务器", "阿里云"],
    )

    assert item.item_type == "secret"
    assert item.content_text is None
    assert item.encrypted_secret != plaintext
    assert plaintext not in item.encrypted_secret


def test_secret_memory_search_is_masked(db_session, secret_key):
    """验证敏感搜索结果默认隐藏明文并可单独解密。"""

    store = MemoryVectorStore()
    service = MemoryService(db_session, store)
    item = service.create_secret(
        "阿里云服务器账号",
        "账号：admin，密码：VerySecret123",
        "服务器登录信息",
        ["服务器"],
    )

    results = service.search("服务器")
    revealed = service.reveal_secret(item.id)

    assert results[0]["masked"] is True
    assert results[0]["snippet"] == "这是敏感信息，默认隐藏"
    assert revealed["secret_content"] == "账号：admin，密码：VerySecret123"


def test_secret_plaintext_not_in_searchable_text_or_vector(db_session, secret_key):
    """确认敏感明文不会进入 searchable_text 或向量库文本。"""

    store = MemoryVectorStore()
    plaintext = "token=sk-sensitive-value"
    item = MemoryService(db_session, store).create_secret(
        "部署令牌", plaintext, "生产环境部署凭据", ["部署", "令牌"]
    )

    assert plaintext not in item.searchable_text
    assert plaintext not in store.chunks[0]["text"]
    assert "sk-sensitive-value" not in store.chunks[0]["text"]


def test_secret_result_does_not_enter_llm_prompt(db_session, secret_key):
    """确认 RAG 命中敏感条目时不会调用 LLM。"""

    store = MemoryVectorStore()
    MemoryService(db_session, store).create_secret(
        "阿里云服务器密码",
        "密码：VerySecret123",
        "服务器登录凭据",
        ["阿里云", "服务器"],
    )

    result = RAGService(vector_store=store, llm_client=FailIfCalledLLM()).answer("服务器")

    assert "敏感信息" in result["answer"]
    assert result["references"][0]["is_sensitive"] is True
    assert "VerySecret123" not in str(result)


def test_missing_secret_key_has_clear_error(monkeypatch):
    """验证未配置 MEMORY_SECRET_KEY 时给出可操作的禁用提示。"""

    monkeypatch.delenv("MEMORY_SECRET_KEY", raising=False)
    settings = Settings(memory_secret_key="")

    with pytest.raises(MemorySecretConfigurationError, match="MEMORY_SECRET_KEY"):
        get_memory_cipher(settings)


def test_secret_api_reports_missing_key_before_vector_initialization(db_session, monkeypatch):
    """验证敏感接口优先返回密钥缺失提示，而不是模型配置错误。"""

    monkeypatch.delenv("MEMORY_SECRET_KEY", raising=False)
    get_settings.cache_clear()
    request = SecretMemoryRequest(
        title="测试账号",
        secret_content="密码：test",
        note="测试敏感信息",
        tags=["测试"],
    )

    with pytest.raises(HTTPException) as exc_info:
        create_secret_memory(request, db_session)

    assert exc_info.value.status_code == 503
    assert "MEMORY_SECRET_KEY" in str(exc_info.value.detail)
    get_settings.cache_clear()


def test_memory_overview_lists_all_item_types(db_session, secret_key, tmp_path):
    """验证知识库总览安全返回文字、图片和敏感条目。"""

    store = MemoryVectorStore()
    service = MemoryService(db_session, store)
    service.create_text("文字标题", "文字正文", ["文字"])
    service.create_image(
        "图片标题",
        "图片备注",
        ["图片"],
        str(tmp_path / "demo.png"),
        "/uploads/images/demo.png",
        "image/png",
        10,
    )
    service.create_secret("敏感标题", "密码：secret", "安全备注", ["敏感"])

    items = service.list_items()

    assert {item["item_type"] for item in items} == {"text", "image", "secret"}
    secret_item = next(item for item in items if item["item_type"] == "secret")
    assert secret_item["content_text"] is None
    assert "密码：secret" not in str(secret_item)
    assert "encrypted_secret" not in secret_item


def test_memory_overview_does_not_initialize_vector_store(db_session, monkeypatch):
    """验证仅查看总览时不需要模型密钥或向量库可用。"""

    create_store = MemoryVectorStore()
    MemoryService(db_session, create_store).create_text("标题", "正文", [])

    def fail_if_called():
        """若列表错误初始化向量库则使测试失败。"""

        raise AssertionError("总览列表不应初始化向量库")

    monkeypatch.setattr("app.memory_service.get_vector_store", fail_if_called)

    assert MemoryService(db_session).list_items()[0]["title"] == "标题"


def test_update_text_memory_replaces_vector_content(db_session):
    """验证编辑文字记忆会替换旧向量文本并保留条目 ID。"""

    store = MemoryVectorStore()
    service = MemoryService(db_session, store)
    item = service.create_text("旧标题", "旧正文", ["旧标签"])

    updated = service.update_item(
        item.id,
        title="新标题",
        content="新正文",
        note="",
        tags=["新标签"],
    )

    assert updated.id == item.id
    assert len(store.chunks) == 1
    assert "新正文" in store.chunks[0]["text"]
    assert "旧正文" not in store.chunks[0]["text"]


def test_update_secret_keeps_or_replaces_encrypted_content(db_session, secret_key):
    """验证敏感编辑默认保留原密文，明确提交时才替换敏感正文。"""

    store = MemoryVectorStore()
    service = MemoryService(db_session, store)
    item = service.create_secret("账号", "密码：old", "旧备注", ["服务器"])
    original_token = item.encrypted_secret

    service.update_item(
        item.id,
        title="服务器账号",
        content=None,
        note="新备注",
        tags=["生产环境"],
        secret_hint="生产服务器账号",
    )
    assert item.encrypted_secret == original_token
    assert service.reveal_secret(item.id)["secret_content"] == "密码：old"

    service.update_item(
        item.id,
        title="服务器账号",
        content=None,
        note="新备注",
        tags=["生产环境"],
        secret_hint="生产服务器账号",
        secret_content="密码：new",
    )
    assert item.encrypted_secret != original_token
    assert service.reveal_secret(item.id)["secret_content"] == "密码：new"
    assert "密码：new" not in store.chunks[0]["text"]


def test_delete_image_memory_removes_vector_and_file(db_session, tmp_path):
    """验证删除图片条目会删除向量、数据库记录和图片原文件。"""

    image_path = tmp_path / "demo.png"
    image_path.write_bytes(b"image")
    store = MemoryVectorStore()
    service = MemoryService(db_session, store)
    item = service.create_image(
        "图片标题",
        "图片备注",
        ["图片"],
        str(image_path),
        "/uploads/images/demo.png",
        "image/png",
        5,
    )

    service.delete_item(item.id)

    assert db_session.get(KnowledgeItem, item.id) is None
    assert store.chunks == []
    assert not image_path.exists()
