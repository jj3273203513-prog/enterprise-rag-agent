"""提供 Mock、本地模型和智谱 Embedding-3 的统一向量化接口。"""

from __future__ import annotations

import hashlib
import math
from abc import ABC, abstractmethod
from functools import lru_cache

import requests

from .config import Settings, get_settings


class EmbeddingService(ABC):
    """定义文档和查询文本向量化服务的统一接口。"""

    @abstractmethod
    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        """批量将文本转换为向量，并保持输入与输出顺序一致。"""

        raise NotImplementedError

    def embed_query(self, text: str) -> list[float]:
        """将单条查询文本转换为向量。"""

        return self.embed_documents([text])[0]


class MockEmbeddingService(EmbeddingService):
    """生成确定性轻量向量，供离线演示和自动化测试使用。"""

    dimension = 384

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        """逐条生成固定维度的 Mock 向量。"""

        return [self._embed(text) for text in texts]

    def _embed(self, text: str) -> list[float]:
        """通过字符哈希构造可复现且已归一化的稀疏向量。"""

        vector = [0.0] * self.dimension
        normalized = text.lower().strip()
        tokens = list(normalized)
        tokens.extend(normalized[index : index + 2] for index in range(len(normalized) - 1))
        for token in tokens:
            digest = hashlib.md5(token.encode("utf-8"), usedforsecurity=False).digest()
            index = int.from_bytes(digest[:4], "little") % self.dimension
            vector[index] += 1.0 if digest[4] % 2 == 0 else -1.0
        norm = math.sqrt(sum(value * value for value in vector)) or 1.0
        return [value / norm for value in vector]


class LocalEmbeddingService(EmbeddingService):
    """使用 sentence-transformers 加载本地向量模型。"""

    def __init__(self, settings: Settings):
        """加载配置指定的模型，并在失败时给出可操作的错误提示。"""

        try:
            from sentence_transformers import SentenceTransformer

            self.model = SentenceTransformer(settings.embedding_model)
            self.batch_size = settings.embedding_batch_size
        except Exception as exc:
            raise RuntimeError(
                "本地 Embedding 模型加载失败。请检查网络/磁盘，或将 "
                "EMBEDDING_PROVIDER=mock 用于离线演示。原始错误："
                f"{exc}"
            ) from exc

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        """批量生成本地模型向量，并要求模型直接执行归一化。"""

        vectors = self.model.encode(
            texts,
            batch_size=self.batch_size,
            normalize_embeddings=True,
            show_progress_bar=False,
        )
        return vectors.tolist()


class ApiEmbeddingService(EmbeddingService):
    """调用 OpenAI-compatible 文本向量 API，并处理批量与归一化。"""

    def __init__(self, settings: Settings):
        """校验 API 配置以及智谱 Embedding-3 的批量和维度约束。"""

        if not settings.embedding_api_base or not settings.embedding_api_key:
            key_hint = (
                "ZHIPU_API_KEY，也可单独使用 EMBEDDING_API_KEY 覆盖"
                if settings.embedding_provider == "zhipu"
                else "EMBEDDING_API_BASE 和 EMBEDDING_API_KEY"
            )
            raise ValueError(f"API Embedding 需要配置 {key_hint}")
        if settings.embedding_batch_size <= 0:
            raise ValueError("EMBEDDING_BATCH_SIZE 必须大于 0")
        if settings.embedding_provider == "zhipu" and settings.embedding_batch_size > 64:
            raise ValueError("Embedding-3 单次批量最多支持 64 条文本")
        if (
            settings.embedding_provider == "zhipu"
            and settings.embedding_dimensions not in {256, 512, 1024, 2048}
        ):
            raise ValueError("Embedding-3 的 EMBEDDING_DIMENSIONS 仅支持 256/512/1024/2048")
        self.settings = settings

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        """按配置批量大小调用远程 API，并合并全部向量结果。"""

        if not texts:
            return []
        vectors: list[list[float]] = []
        for start in range(0, len(texts), self.settings.embedding_batch_size):
            batch = texts[start : start + self.settings.embedding_batch_size]
            vectors.extend(self._request_batch(batch))
        return vectors

    def _request_batch(self, texts: list[str]) -> list[list[float]]:
        """发送单批向量请求，并按响应 index 恢复原始输入顺序。"""

        url = f"{self.settings.embedding_api_base.rstrip('/')}/embeddings"
        payload = {"model": self.settings.embedding_model, "input": texts}
        if self.settings.embedding_provider == "zhipu":
            # dimensions 是 Embedding-3 的可选能力，通用兼容服务未必接受该字段。
            payload["dimensions"] = self.settings.embedding_dimensions
        try:
            response = requests.post(
                url,
                headers={
                    "Authorization": f"Bearer {self.settings.embedding_api_key}",
                    "Content-Type": "application/json",
                },
                json=payload,
                timeout=30,
            )
            response.raise_for_status()
            # API 可能不保证 data 数组天然有序，必须按 index 排序后再返回。
            items = sorted(response.json()["data"], key=lambda item: item["index"])
            return [self._normalize(item["embedding"]) for item in items]
        except Exception as exc:
            detail = getattr(getattr(exc, "response", None), "text", "")
            provider = "智谱 Embedding-3" if self.settings.embedding_provider == "zhipu" else "Embedding API"
            raise RuntimeError(f"{provider} 请求失败：{exc} {detail}".strip()) from exc

    @staticmethod
    def _normalize(vector: list[float]) -> list[float]:
        """对向量执行 L2 归一化，统一 Chroma 与 FAISS 的余弦检索行为。"""

        norm = math.sqrt(sum(value * value for value in vector)) or 1.0
        return [value / norm for value in vector]


class ZhipuEmbeddingService(ApiEmbeddingService):
    """通过智谱官方兼容端点调用 Embedding-3。"""


@lru_cache
def get_embedding_service() -> EmbeddingService:
    """根据配置创建并缓存当前进程使用的向量化服务。"""

    settings = get_settings()
    providers = {
        "mock": lambda: MockEmbeddingService(),
        "local": lambda: LocalEmbeddingService(settings),
        "api": lambda: ApiEmbeddingService(settings),
        "zhipu": lambda: ZhipuEmbeddingService(settings),
    }
    if settings.embedding_provider not in providers:
        raise ValueError(f"未知 EMBEDDING_PROVIDER：{settings.embedding_provider}")
    return providers[settings.embedding_provider]()
