"""封装 Chroma、FAISS 和预留 Milvus 的统一向量存储接口。"""

from __future__ import annotations

import json
from abc import ABC, abstractmethod
from functools import lru_cache
from pathlib import Path
from typing import Any

from .config import Settings, get_settings
from .embeddings import EmbeddingService, get_embedding_service


class VectorStoreService(ABC):
    """定义切片写入、相似检索、文档删除和统计查询接口。"""

    @abstractmethod
    def add_chunks(self, chunks: list[dict[str, Any]]) -> dict[str, Any]:
        """写入文档切片并返回新增数量等统计信息。"""

        raise NotImplementedError

    @abstractmethod
    def search(self, query: str, top_k: int = 5) -> list[dict[str, Any]]:
        """检索与查询最相关的切片，并返回文本、元数据和相似度。"""

        raise NotImplementedError

    @abstractmethod
    def delete_document(self, document_id: int) -> bool:
        """删除指定文档的全部向量，返回是否确实发生删除。"""

        raise NotImplementedError

    @abstractmethod
    def delete_knowledge_item(self, item_id: int) -> bool:
        """删除指定知识条目的向量，供删除和失败补偿使用。"""

        raise NotImplementedError

    @abstractmethod
    def update_document_metadata(self, document_id: int, file_name: str) -> bool:
        """更新指定上传文档全部切片的展示名称。"""

        raise NotImplementedError

    @abstractmethod
    def list_stats(self) -> dict[str, Any]:
        """返回向量库类型和当前切片数量。"""

        raise NotImplementedError


class ChromaVectorStoreService(VectorStoreService):
    """使用 Chroma PersistentClient 持久化文本、元数据和向量。"""

    collection_name = "enterprise_knowledge"

    def __init__(self, settings: Settings, embeddings: EmbeddingService):
        """初始化余弦距离集合，并保留向量化服务供写入和查询使用。"""

        try:
            import chromadb

            self.client = chromadb.PersistentClient(path=str(settings.chroma_dir))
            self.collection = self._get_or_create_collection()
            self.embeddings = embeddings
        except Exception as exc:
            raise RuntimeError(f"Chroma 初始化失败：{exc}") from exc

    def _get_or_create_collection(self):
        """获取默认 Chroma 集合，不存在时按余弦距离配置创建。"""

        return self.client.get_or_create_collection(
            name=self.collection_name,
            metadata={"hnsw:space": "cosine"},
        )

    def _reset_empty_collection(self) -> None:
        """删除并重建空集合，用于安全迁移已固化的旧向量维度。"""

        if self.collection.count() != 0:
            raise RuntimeError(
                "当前 Chroma 知识库仍包含旧维度向量，不能自动删除。"
                "请备份数据后清空向量索引并重新上传全部文档。"
            )
        self.client.delete_collection(self.collection_name)
        self.collection = self._get_or_create_collection()

    @staticmethod
    def _is_dimension_mismatch(exc: Exception) -> bool:
        """判断 Chroma 异常是否由集合向量维度与新向量不一致引起。"""

        message = str(exc).lower()
        return "dimension" in message and (
            "expecting embedding" in message
            or "dimensionality" in message
            or "dimension mismatch" in message
        )

    def add_chunks(self, chunks: list[dict[str, Any]]) -> dict[str, Any]:
        """使用 stable_id 幂等写入切片，并安全处理空集合维度迁移。"""

        if not chunks:
            return {"added": 0}
        vectors = self.embeddings.embed_documents([chunk["text"] for chunk in chunks])
        payload = {
            "ids": [chunk["metadata"]["stable_id"] for chunk in chunks],
            "documents": [chunk["text"] for chunk in chunks],
            "metadatas": [_sanitize_metadata(chunk["metadata"]) for chunk in chunks],
            "embeddings": vectors,
        }
        try:
            self.collection.upsert(**payload)
        except Exception as exc:
            if not self._is_dimension_mismatch(exc):
                raise
            if self.collection.count() != 0:
                raise RuntimeError(
                    "Embedding 向量维度与现有 Chroma 索引不一致，且知识库中仍有数据。"
                    "请使用当前 Embedding 模型重新建立全部文档索引。"
                ) from exc

            # Chroma 即使删除全部记录也会保留首次写入的向量维度。
            # 空集合没有业务数据，可以安全重建并用新模型维度重试一次。
            self._reset_empty_collection()
            self.collection.upsert(**payload)
        return {"added": len(chunks)}

    def search(self, query: str, top_k: int = 5) -> list[dict[str, Any]]:
        """将查询向量化，并把 Chroma 余弦距离转换为相似度。"""

        count = self.collection.count()
        if count == 0:
            return []
        result = self.collection.query(
            query_embeddings=[self.embeddings.embed_query(query)],
            n_results=min(top_k, count),
            include=["documents", "metadatas", "distances"],
        )
        documents = result.get("documents", [[]])[0]
        metadatas = result.get("metadatas", [[]])[0]
        distances = result.get("distances", [[]])[0]
        # Chroma cosine collection 返回距离，项目统一对外暴露越大越相关的 score。
        return [
            {
                "text": text,
                "metadata": metadata or {},
                "score": round(max(0.0, 1.0 - float(distance)), 6),
            }
            for text, metadata, distance in zip(documents, metadatas, distances)
        ]

    def delete_document(self, document_id: int) -> bool:
        """通过 metadata 条件删除属于指定文档的全部切片。"""

        before = self.collection.count()
        self.collection.delete(where={"document_id": document_id})
        return self.collection.count() < before

    def delete_knowledge_item(self, item_id: int) -> bool:
        """通过 metadata 条件删除指定知识条目的向量。"""

        before = self.collection.count()
        self.collection.delete(where={"knowledge_item_id": item_id})
        return self.collection.count() < before

    def update_document_metadata(self, document_id: int, file_name: str) -> bool:
        """更新 Chroma 中指定文档全部切片的文件名和来源。"""

        result = self.collection.get(where={"document_id": document_id}, include=["metadatas"])
        ids = result.get("ids", [])
        metadatas = result.get("metadatas", [])
        if not ids:
            return False
        updated = []
        for metadata in metadatas:
            current = dict(metadata or {})
            current["file_name"] = file_name
            current["source"] = file_name
            updated.append(_sanitize_metadata(current))
        self.collection.update(ids=ids, metadatas=updated)
        return True

    def list_stats(self) -> dict[str, Any]:
        """返回 Chroma 后端名称和集合中的切片总数。"""

        return {"backend": "chroma", "chunk_count": self.collection.count()}


class FAISSVectorStoreService(VectorStoreService):
    """使用 FAISS 保存向量，并以 JSON 旁路保存文本和元数据。"""

    def __init__(self, settings: Settings, embeddings: EmbeddingService):
        """加载 FAISS、NumPy、已有索引文件和切片记录。"""

        try:
            import faiss
            import numpy as np

            self.faiss = faiss
            self.np = np
        except ImportError as exc:
            raise RuntimeError("FAISS 未安装，请执行 pip install faiss-cpu") from exc
        self.embeddings = embeddings
        self.directory = settings.faiss_dir
        self.index_path = self.directory / "index.faiss"
        self.chunks_path = self.directory / "chunks.json"
        self.directory.mkdir(parents=True, exist_ok=True)
        self.records = self._load_records()
        self.index = self._load_index()

    def _load_records(self) -> list[dict[str, Any]]:
        """从 JSON 文件读取与 FAISS 行号一一对应的切片记录。"""

        if not self.chunks_path.exists():
            return []
        return json.loads(self.chunks_path.read_text(encoding="utf-8"))

    def _load_index(self):
        """读取已有 FAISS 索引；首次运行时返回空值。"""

        if self.index_path.exists():
            return self.faiss.read_index(str(self.index_path))
        return None

    def _persist(self) -> None:
        """将切片 JSON 和 FAISS 索引同步写入磁盘。"""

        self.chunks_path.write_text(
            json.dumps(self.records, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        if self.index is not None:
            self.faiss.write_index(self.index, str(self.index_path))
        elif self.index_path.exists():
            self.index_path.unlink()

    def _rebuild(self) -> None:
        """根据当前切片记录重新生成完整索引。"""

        if not self.records:
            self.index = None
            self._persist()
            return
        # IndexFlatIP 配合单位向量时，内积等价于余弦相似度。
        vectors = self.np.asarray(
            self.embeddings.embed_documents([item["text"] for item in self.records]),
            dtype="float32",
        )
        self.faiss.normalize_L2(vectors)
        self.index = self.faiss.IndexFlatIP(vectors.shape[1])
        self.index.add(vectors)
        self._persist()

    def add_chunks(self, chunks: list[dict[str, Any]]) -> dict[str, Any]:
        """跳过 stable_id 已存在的切片，并增量追加新向量。"""

        if not chunks:
            return {"added": 0}
        existing = {item["metadata"]["stable_id"] for item in self.records}
        new_chunks = [chunk for chunk in chunks if chunk["metadata"]["stable_id"] not in existing]
        if not new_chunks:
            return {"added": 0}

        vectors = self.np.asarray(
            self.embeddings.embed_documents([chunk["text"] for chunk in new_chunks]),
            dtype="float32",
        )
        self.faiss.normalize_L2(vectors)
        if self.index is None:
            self.index = self.faiss.IndexFlatIP(vectors.shape[1])
        if self.index.d != vectors.shape[1]:
            # 不同模型或维度的向量不能写入同一 FAISS 索引。
            raise RuntimeError("Embedding 向量维度已变化，请清空 FAISS 数据后重新索引")
        self.index.add(vectors)
        self.records.extend(new_chunks)
        self._persist()
        return {"added": len(new_chunks)}

    def search(self, query: str, top_k: int = 5) -> list[dict[str, Any]]:
        """执行归一化内积检索，并按索引行号找回文本和元数据。"""

        if self.index is None or not self.records:
            return []
        vector = self.np.asarray([self.embeddings.embed_query(query)], dtype="float32")
        self.faiss.normalize_L2(vector)
        scores, indexes = self.index.search(vector, min(top_k, len(self.records)))
        return [
            {
                "text": self.records[index]["text"],
                "metadata": self.records[index]["metadata"],
                "score": round(float(score), 6),
            }
            for score, index in zip(scores[0], indexes[0])
            if index >= 0
        ]

    def delete_document(self, document_id: int) -> bool:
        """删除文档记录并重建索引，保证 FAISS 行号与 JSON 继续对齐。"""

        previous_count = len(self.records)
        self.records = [
            item
            for item in self.records
            if int(item["metadata"].get("document_id", -1)) != document_id
        ]
        changed = len(self.records) != previous_count
        if changed:
            # IndexFlatIP 不提供当前设计所需的稳定业务 ID 删除，因此采用全量重建。
            self._rebuild()
        return changed

    def delete_knowledge_item(self, item_id: int) -> bool:
        """删除指定知识条目的记录并重建索引。"""

        previous_count = len(self.records)
        self.records = [
            item
            for item in self.records
            if int(item["metadata"].get("knowledge_item_id", -1)) != item_id
        ]
        changed = len(self.records) != previous_count
        if changed:
            self._rebuild()
        return changed

    def update_document_metadata(self, document_id: int, file_name: str) -> bool:
        """更新 FAISS 旁路记录中的文件名并持久化，不重新计算向量。"""

        changed = False
        for item in self.records:
            metadata = item.get("metadata", {})
            if int(metadata.get("document_id", -1)) == document_id:
                metadata["file_name"] = file_name
                metadata["source"] = file_name
                changed = True
        if changed:
            self._persist()
        return changed

    def list_stats(self) -> dict[str, Any]:
        """返回 FAISS 后端名称和 JSON 记录数量。"""

        return {"backend": "faiss", "chunk_count": len(self.records)}


class MilvusVectorStoreService(VectorStoreService):
    """保留 Milvus 接口位置，当前版本尚未提供集合结构实现。"""

    def __init__(self, settings: Settings, embeddings: EmbeddingService):
        """保存配置后明确阻止未完成的 Milvus 后端被误用。"""

        self.settings = settings
        self.embeddings = embeddings
        raise RuntimeError(
            "Milvus 接口已预留但默认未启用。请参考 README 配置 collection schema 后启用。"
        )

    def add_chunks(self, chunks: list[dict[str, Any]]) -> dict[str, Any]:
        """预留 Milvus 切片写入接口。"""

        raise NotImplementedError

    def search(self, query: str, top_k: int = 5) -> list[dict[str, Any]]:
        """预留 Milvus 相似检索接口。"""

        raise NotImplementedError

    def delete_document(self, document_id: int) -> bool:
        """预留 Milvus 文档删除接口。"""

        raise NotImplementedError

    def delete_knowledge_item(self, item_id: int) -> bool:
        """预留 Milvus 知识条目删除接口。"""

        raise NotImplementedError

    def update_document_metadata(self, document_id: int, file_name: str) -> bool:
        """预留 Milvus 文档 metadata 更新接口。"""

        raise NotImplementedError

    def list_stats(self) -> dict[str, Any]:
        """预留 Milvus 统计查询接口。"""

        raise NotImplementedError


def _sanitize_metadata(metadata: dict[str, Any]) -> dict[str, str | int | float | bool]:
    """过滤 Chroma 不支持的空值和复杂 metadata 类型。"""

    return {
        key: value
        for key, value in metadata.items()
        if isinstance(value, (str, int, float, bool)) and value is not None
    }


@lru_cache
def get_vector_store() -> VectorStoreService:
    """根据配置创建并缓存当前进程使用的向量库服务。"""

    settings = get_settings()
    embeddings = get_embedding_service()
    services = {
        "chroma": ChromaVectorStoreService,
        "faiss": FAISSVectorStoreService,
        "milvus": MilvusVectorStoreService,
    }
    service_class = services.get(settings.vector_store)
    if service_class is None:
        raise ValueError(f"未知 VECTOR_STORE：{settings.vector_store}")
    return service_class(settings, embeddings)
