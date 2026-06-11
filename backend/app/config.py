"""集中读取环境变量，并提供应用运行所需的类型化配置。"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv


BACKEND_DIR = Path(__file__).resolve().parents[1]
PROJECT_DIR = BACKEND_DIR.parent
load_dotenv(PROJECT_DIR / ".env")
load_dotenv(BACKEND_DIR / ".env", override=True)


def _path_from_env(name: str, default: str) -> Path:
    """读取路径配置，并将相对路径统一解析到后端目录下。"""

    value = Path(os.getenv(name, default))
    return value if value.is_absolute() else (BACKEND_DIR / value).resolve()


@dataclass(frozen=True)
class Settings:
    """保存后端、模型、向量库和持久化目录等运行参数。"""

    app_name: str = field(default_factory=lambda: os.getenv("APP_NAME", "Enterprise RAG Agent"))
    backend_host: str = field(default_factory=lambda: os.getenv("BACKEND_HOST", "0.0.0.0"))
    backend_port: int = field(default_factory=lambda: int(os.getenv("BACKEND_PORT", "8000")))

    vector_store: str = field(default_factory=lambda: os.getenv("VECTOR_STORE", "chroma").lower())
    chroma_dir: Path = field(default_factory=lambda: _path_from_env("CHROMA_DIR", "./data/chroma"))
    faiss_dir: Path = field(default_factory=lambda: _path_from_env("FAISS_DIR", "./data/faiss"))
    milvus_uri: str = field(default_factory=lambda: os.getenv("MILVUS_URI", "http://localhost:19530"))

    upload_dir: Path = field(default_factory=lambda: _path_from_env("UPLOAD_DIR", "./data/uploads"))
    memory_image_dir: Path = field(
        default_factory=lambda: _path_from_env("MEMORY_IMAGE_DIR", "./data/uploads/images")
    )
    sqlite_db_path: Path = field(
        default_factory=lambda: _path_from_env("SQLITE_DB_PATH", "./data/sqlite/app.db")
    )
    memory_secret_key: str = field(default_factory=lambda: os.getenv("MEMORY_SECRET_KEY", ""))

    zhipu_api_key: str = field(default_factory=lambda: os.getenv("ZHIPU_API_KEY", ""))
    zhipu_api_base: str = field(
        default_factory=lambda: os.getenv(
            "ZHIPU_API_BASE", "https://open.bigmodel.cn/api/paas/v4"
        )
    )
    embedding_provider: str = field(
        default_factory=lambda: os.getenv("EMBEDDING_PROVIDER", "zhipu").lower()
    )
    embedding_model: str = field(
        default_factory=lambda: os.getenv("EMBEDDING_MODEL", "embedding-3")
    )
    embedding_batch_size: int = field(
        default_factory=lambda: int(os.getenv("EMBEDDING_BATCH_SIZE", "16"))
    )
    embedding_dimensions: int = field(
        default_factory=lambda: int(os.getenv("EMBEDDING_DIMENSIONS", "2048"))
    )
    embedding_api_key: str = field(
        default_factory=lambda: os.getenv("EMBEDDING_API_KEY") or os.getenv("ZHIPU_API_KEY", "")
    )
    embedding_api_base: str = field(
        default_factory=lambda: os.getenv("EMBEDDING_API_BASE")
        or os.getenv("ZHIPU_API_BASE", "https://open.bigmodel.cn/api/paas/v4")
    )

    llm_provider: str = field(default_factory=lambda: os.getenv("LLM_PROVIDER", "zhipu").lower())
    llm_api_key: str = field(
        default_factory=lambda: os.getenv("LLM_API_KEY") or os.getenv("ZHIPU_API_KEY", "")
    )
    llm_api_base: str = field(
        default_factory=lambda: os.getenv("LLM_API_BASE")
        or os.getenv("ZHIPU_API_BASE", "https://open.bigmodel.cn/api/paas/v4")
    )
    llm_model: str = field(default_factory=lambda: os.getenv("LLM_MODEL", "glm-5.1"))
    llm_temperature: float = field(
        default_factory=lambda: float(os.getenv("LLM_TEMPERATURE", "0.2"))
    )
    llm_thinking_type: str = field(
        default_factory=lambda: os.getenv("LLM_THINKING_TYPE", "enabled").lower()
    )

    chunk_size: int = field(default_factory=lambda: int(os.getenv("CHUNK_SIZE", "800")))
    chunk_overlap: int = field(default_factory=lambda: int(os.getenv("CHUNK_OVERLAP", "120")))
    top_k: int = field(default_factory=lambda: int(os.getenv("TOP_K", "5")))
    score_threshold: float = field(
        default_factory=lambda: float(os.getenv("SCORE_THRESHOLD", "0.0"))
    )
    frontend_origins: tuple[str, ...] = field(
        default_factory=lambda: tuple(
            item.strip()
            for item in os.getenv(
                "FRONTEND_ORIGINS",
                (
                    "http://127.0.0.1:5173,http://localhost:5173,"
                    "http://127.0.0.1:4173,http://localhost:4173,"
                    "http://127.0.0.1:3000,http://localhost:3000"
                ),
            ).split(",")
            if item.strip()
        )
    )

    def ensure_directories(self) -> None:
        """创建上传、向量库和 SQLite 所需的持久化目录。"""

        for path in (
            self.upload_dir,
            self.memory_image_dir,
            self.chroma_dir,
            self.faiss_dir,
            self.sqlite_db_path.parent,
        ):
            path.mkdir(parents=True, exist_ok=True)


@lru_cache
def get_settings() -> Settings:
    """返回进程级缓存配置，避免重复解析环境变量和创建目录。"""

    settings = Settings()
    settings.ensure_directories()
    return settings
