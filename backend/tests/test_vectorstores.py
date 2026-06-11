"""验证 Chroma 向量维度迁移时的数据安全行为。"""

from __future__ import annotations

from uuid import uuid4

import pytest

from app.config import Settings
from app.embeddings import EmbeddingService
from app.vectorstores import ChromaVectorStoreService


class FixedEmbeddingService(EmbeddingService):
    """返回指定维度的固定单位向量，便于构造维度迁移场景。"""

    def __init__(self, dimension: int):
        """保存测试所需的向量维度。"""

        self.dimension = dimension

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        """为每条文本返回相同维度的固定向量。"""

        return [[1.0] + [0.0] * (self.dimension - 1) for _ in texts]


def _chunk(document_id: int) -> dict:
    """构造包含 Chroma 必需字段的测试切片。"""

    return {
        "text": f"测试文档 {document_id}",
        "metadata": {
            "stable_id": uuid4().hex,
            "document_id": document_id,
            "file_name": f"{document_id}.txt",
            "chunk_id": 0,
        },
    }


def test_chroma_recreates_empty_collection_when_dimension_changes(tmp_path):
    """验证旧向量删空后切换维度会自动重建集合并成功写入。"""

    settings = Settings(chroma_dir=tmp_path / "chroma")
    old_store = ChromaVectorStoreService(settings, FixedEmbeddingService(384))
    old_store.add_chunks([_chunk(1)])
    assert old_store.delete_document(1) is True
    assert old_store.list_stats()["chunk_count"] == 0

    new_store = ChromaVectorStoreService(settings, FixedEmbeddingService(2048))
    result = new_store.add_chunks([_chunk(2)])

    assert result == {"added": 1}
    assert new_store.list_stats()["chunk_count"] == 1


def test_chroma_refuses_to_delete_non_empty_collection_on_dimension_change(tmp_path):
    """验证知识库仍有旧向量时不会为适配新维度而自动删除数据。"""

    settings = Settings(chroma_dir=tmp_path / "chroma")
    old_store = ChromaVectorStoreService(settings, FixedEmbeddingService(384))
    old_store.add_chunks([_chunk(1)])

    new_store = ChromaVectorStoreService(settings, FixedEmbeddingService(2048))
    with pytest.raises(RuntimeError, match="知识库中仍有数据"):
        new_store.add_chunks([_chunk(2)])

    assert old_store.list_stats()["chunk_count"] == 1


def test_chroma_updates_document_display_metadata(tmp_path):
    """验证文档重命名会同步更新 Chroma 切片 metadata。"""

    settings = Settings(chroma_dir=tmp_path / "chroma")
    store = ChromaVectorStoreService(settings, FixedEmbeddingService(384))
    chunk = _chunk(7)
    chunk["metadata"]["source"] = "old.txt"
    store.add_chunks([chunk])

    assert store.update_document_metadata(7, "new-name.txt") is True
    result = store.collection.get(where={"document_id": 7}, include=["metadatas"])

    assert result["metadatas"][0]["file_name"] == "new-name.txt"
    assert result["metadatas"][0]["source"] == "new-name.txt"
