"""实现文字、图片和敏感记忆的入库、搜索与按需解密。"""

from __future__ import annotations

import json
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from .config import get_settings
from .memory_crypto import decrypt_secret, encrypt_secret
from .models import DocumentRecord, KnowledgeItem
from .vectorstores import VectorStoreService, get_vector_store


def normalize_tags(tags: list[str]) -> list[str]:
    """去除空标签和重复标签，并保留首次出现顺序。"""

    normalized: list[str] = []
    seen: set[str] = set()
    for tag in tags:
        value = tag.strip()
        if value and value not in seen:
            seen.add(value)
            normalized.append(value)
    return normalized


def build_searchable_text(
    title: str,
    content: str = "",
    note: str = "",
    tags: list[str] | None = None,
    secret_hint: str = "",
) -> str:
    """组合允许进入 Embedding 和向量库的可搜索文本。"""

    tag_text = " ".join(tags or [])
    return "\n".join(
        part.strip() for part in (title, content, note, tag_text, secret_hint) if part.strip()
    )


class MemoryService:
    """协调知识条目的数据库、加密和向量存储操作。"""

    def __init__(self, db: Session, vector_store: VectorStoreService | None = None):
        """保存数据库会话，并允许测试注入临时向量库。"""

        self.db = db
        self._vector_store = vector_store

    @property
    def vector_store(self) -> VectorStoreService:
        """按需创建向量库，避免列表和解密接口无故依赖模型配置。"""

        if self._vector_store is None:
            self._vector_store = get_vector_store()
        return self._vector_store

    def create_text(
        self,
        title: str,
        content: str,
        tags: list[str],
    ) -> KnowledgeItem:
        """创建普通文字记忆并将完整可搜索内容写入向量库。"""

        clean_title = title.strip()
        clean_content = content.strip()
        if not clean_title or not clean_content:
            raise ValueError("标题和正文内容不能为空")
        clean_tags = normalize_tags(tags)
        return self._create_item(
            KnowledgeItem(
                item_type="text",
                title=clean_title,
                content_text=clean_content,
                searchable_text=build_searchable_text(
                    clean_title, content=clean_content, tags=clean_tags
                ),
                tags_json=json.dumps(clean_tags, ensure_ascii=False),
                source_type="manual_text",
                is_sensitive=False,
            )
        )

    def create_secret(
        self,
        title: str,
        secret_content: str,
        note: str,
        tags: list[str],
        secret_hint: str | None = None,
    ) -> KnowledgeItem:
        """加密敏感明文，仅将安全描述写入 Embedding 和向量库。"""

        clean_title = title.strip()
        clean_secret = secret_content.strip()
        clean_note = note.strip()
        if not clean_title or not clean_secret:
            raise ValueError("标题和敏感内容不能为空")
        clean_tags = normalize_tags(tags)
        clean_hint = (secret_hint or clean_title).strip()
        encrypted_secret = encrypt_secret(clean_secret)
        searchable_text = build_searchable_text(
            clean_title,
            note=clean_note,
            tags=clean_tags,
            secret_hint=clean_hint,
        )
        return self._create_item(
            KnowledgeItem(
                item_type="secret",
                title=clean_title,
                content_text=None,
                searchable_text=searchable_text,
                note=clean_note,
                tags_json=json.dumps(clean_tags, ensure_ascii=False),
                source_type="manual_text",
                is_sensitive=True,
                encrypted_secret=encrypted_secret,
                secret_hint=clean_hint,
            )
        )

    def create_image(
        self,
        title: str,
        note: str,
        tags: list[str],
        file_path: str,
        preview_url: str,
        mime_type: str,
        size_bytes: int,
    ) -> KnowledgeItem:
        """创建图片备注条目，并仅向量化标题、备注和标签。"""

        clean_title = title.strip()
        clean_note = note.strip()
        if not clean_title:
            raise ValueError("图片标题不能为空")
        clean_tags = normalize_tags(tags)
        return self._create_item(
            KnowledgeItem(
                item_type="image",
                title=clean_title,
                content_text=None,
                searchable_text=build_searchable_text(
                    clean_title, note=clean_note, tags=clean_tags
                ),
                note=clean_note,
                tags_json=json.dumps(clean_tags, ensure_ascii=False),
                source_type="image_upload",
                file_path=file_path,
                preview_url=preview_url,
                mime_type=mime_type,
                size_bytes=size_bytes,
                is_sensitive=False,
            )
        )

    def _create_item(self, item: KnowledgeItem) -> KnowledgeItem:
        """在数据库和向量库中创建条目，并尽量补偿部分写入。"""

        vector_written = False
        self.db.add(item)
        try:
            self.db.flush()
            item.vector_id = f"memory-{uuid.uuid4().hex}"
            self.vector_store.add_chunks([self._vector_chunk(item)])
            vector_written = True
            self.db.commit()
            self.db.refresh(item)
            return item
        except Exception:
            self.db.rollback()
            if vector_written and item.id is not None:
                try:
                    self.vector_store.delete_knowledge_item(item.id)
                except Exception:
                    # 补偿失败不能覆盖原始异常，后续可通过 vector_id 排查孤立向量。
                    pass
            raise

    @staticmethod
    def _vector_chunk(item: KnowledgeItem) -> dict[str, Any]:
        """构造兼容现有向量库的单切片知识条目。"""

        tags = json.loads(item.tags_json or "[]")
        metadata: dict[str, Any] = {
            "stable_id": item.vector_id,
            "knowledge_item_id": item.id,
            "item_type": item.item_type,
            "source_type": item.source_type,
            "source": f"memory:{item.id}",
            "file_name": item.title,
            "title": item.title,
            "chunk_id": 0,
            "tags_json": json.dumps(tags, ensure_ascii=False),
            "is_sensitive": item.is_sensitive,
        }
        if item.preview_url:
            metadata["preview_url"] = item.preview_url
        if item.note:
            metadata["note"] = item.note
        return {"text": item.searchable_text, "metadata": metadata}

    def search(self, query: str, top_k: int = 10) -> list[dict[str, Any]]:
        """统一搜索文件切片和知识条目，并返回适合前端展示的结构。"""

        clean_query = query.strip()
        if not clean_query:
            raise ValueError("搜索关键词不能为空")
        settings = get_settings()
        raw_results = self.vector_store.search(clean_query, top_k)
        results: list[dict[str, Any]] = []
        for result in raw_results:
            if result["score"] < settings.score_threshold:
                continue
            metadata = result.get("metadata", {})
            item_id = metadata.get("knowledge_item_id")
            if item_id is not None:
                item = self.db.get(KnowledgeItem, int(item_id))
                if item is not None:
                    results.append(self._serialize_item(item, float(result["score"])))
                continue
            results.append(self._serialize_file_result(result))
        return results

    def list_items(self) -> list[dict[str, Any]]:
        """按更新时间倒序返回全部知识条目，不暴露敏感明文或密文。"""

        statement = select(KnowledgeItem).order_by(KnowledgeItem.updated_at.desc())
        return [self.serialize_overview_item(item) for item in self.db.scalars(statement)]

    def update_item(
        self,
        item_id: int,
        title: str,
        content: str | None,
        note: str,
        tags: list[str],
        secret_hint: str | None = None,
        secret_content: str | None = None,
    ) -> KnowledgeItem:
        """更新知识条目及对应向量，失败时恢复原有向量。"""

        item = self.db.get(KnowledgeItem, item_id)
        if item is None:
            raise LookupError("知识条目不存在")

        old_chunk = self._vector_chunk(item)
        clean_title = title.strip()
        clean_note = note.strip()
        clean_tags = normalize_tags(tags)
        if not clean_title:
            raise ValueError("标题不能为空")

        if item.item_type == "text":
            clean_content = (content or "").strip()
            if not clean_content:
                raise ValueError("文字记忆正文不能为空")
            item.content_text = clean_content
            item.note = ""
            item.searchable_text = build_searchable_text(
                clean_title, content=clean_content, tags=clean_tags
            )
        elif item.item_type == "image":
            item.note = clean_note
            item.searchable_text = build_searchable_text(
                clean_title, note=clean_note, tags=clean_tags
            )
        elif item.item_type == "secret":
            clean_hint = (secret_hint or clean_title).strip()
            if secret_content is not None:
                clean_secret = secret_content.strip()
                if not clean_secret:
                    raise ValueError("新的敏感内容不能为空")
                item.encrypted_secret = encrypt_secret(clean_secret)
            item.note = clean_note
            item.secret_hint = clean_hint
            item.searchable_text = build_searchable_text(
                clean_title,
                note=clean_note,
                tags=clean_tags,
                secret_hint=clean_hint,
            )
        else:
            raise ValueError(f"不支持编辑的知识条目类型：{item.item_type}")

        item.title = clean_title
        item.tags_json = json.dumps(clean_tags, ensure_ascii=False)
        self._replace_vector(item, old_chunk)
        return item

    def delete_item(self, item_id: int) -> None:
        """删除知识条目、对应向量和图片原文件。"""

        item = self.db.get(KnowledgeItem, item_id)
        if item is None:
            raise LookupError("知识条目不存在")
        old_chunk = self._vector_chunk(item)
        image_path = Path(item.file_path) if item.item_type == "image" and item.file_path else None
        vector_deleted = False
        try:
            vector_deleted = self.vector_store.delete_knowledge_item(item.id)
            self.db.delete(item)
            self.db.commit()
        except Exception:
            self.db.rollback()
            if vector_deleted:
                try:
                    self.vector_store.add_chunks([old_chunk])
                except Exception:
                    pass
            raise
        if image_path is not None:
            image_path.unlink(missing_ok=True)

    def _replace_vector(self, item: KnowledgeItem, old_chunk: dict[str, Any]) -> None:
        """用编辑后的可搜索文本替换向量，并在失败时恢复旧向量。"""

        vector_deleted = False
        try:
            vector_deleted = self.vector_store.delete_knowledge_item(item.id)
            self.vector_store.add_chunks([self._vector_chunk(item)])
            self.db.commit()
            self.db.refresh(item)
        except Exception:
            self.db.rollback()
            if vector_deleted:
                try:
                    self.vector_store.delete_knowledge_item(item.id)
                    self.vector_store.add_chunks([old_chunk])
                except Exception:
                    pass
            raise

    def reveal_secret(self, item_id: int) -> dict[str, Any]:
        """解密并返回指定敏感条目，普通条目不允许调用此方法。"""

        item = self.db.get(KnowledgeItem, item_id)
        if item is None:
            raise LookupError("敏感记忆不存在")
        if not item.is_sensitive or item.item_type != "secret" or not item.encrypted_secret:
            raise ValueError("该条目不是可解密的敏感记忆")
        return {
            "id": item.id,
            "title": item.title,
            "secret_content": decrypt_secret(item.encrypted_secret),
        }

    @staticmethod
    def serialize_overview_item(item: KnowledgeItem) -> dict[str, Any]:
        """构造知识库总览条目，敏感类型不返回密文和明文。"""

        return {
            "id": item.id,
            "item_type": item.item_type,
            "title": item.title,
            "content_text": item.content_text if not item.is_sensitive else None,
            "note": item.note,
            "tags": json.loads(item.tags_json or "[]"),
            "source_type": item.source_type,
            "preview_url": item.preview_url,
            "mime_type": item.mime_type,
            "size_bytes": item.size_bytes,
            "is_sensitive": item.is_sensitive,
            "masked": item.is_sensitive,
            "secret_hint": item.secret_hint,
            "created_at": item.created_at,
            "updated_at": item.updated_at,
        }

    @staticmethod
    def _serialize_item(item: KnowledgeItem, score: float) -> dict[str, Any]:
        """从数据库权威字段构造知识条目搜索结果。"""

        tags = json.loads(item.tags_json or "[]")
        snippet = (
            "这是敏感信息，默认隐藏"
            if item.is_sensitive
            else (item.content_text or item.note or item.searchable_text)[:240]
        )
        return {
            "id": str(item.id),
            "item_type": item.item_type,
            "title": item.title,
            "snippet": snippet,
            "note": item.note or None,
            "preview_url": item.preview_url,
            "tags": tags,
            "score": round(score, 4),
            "created_at": item.created_at,
            "is_sensitive": item.is_sensitive,
            "masked": item.is_sensitive,
        }

    def _serialize_file_result(self, result: dict[str, Any]) -> dict[str, Any]:
        """将原有文档切片转换为统一搜索结果。"""

        metadata = result.get("metadata", {})
        document_id = metadata.get("document_id")
        document = (
            self.db.get(DocumentRecord, int(document_id)) if document_id is not None else None
        )
        created_at: datetime | None = document.created_at if document else None
        title = str(metadata.get("file_name", metadata.get("source", "未知文件")))
        return {
            "id": f"file:{document_id or 'unknown'}:{metadata.get('chunk_id', 0)}",
            "item_type": "file",
            "title": title,
            "snippet": str(result.get("text", ""))[:240],
            "note": None,
            "preview_url": None,
            "tags": [],
            "score": round(float(result["score"]), 4),
            "created_at": created_at,
            "is_sensitive": False,
            "masked": False,
        }
