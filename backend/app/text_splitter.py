"""使用 LangChain 分割文档，并为每个切片补充稳定标识。"""

from __future__ import annotations

import hashlib
from typing import Any

from langchain_text_splitters import RecursiveCharacterTextSplitter

from .config import get_settings


def split_documents(
    documents: list[dict[str, Any]],
    chunk_size: int | None = None,
    chunk_overlap: int | None = None,
) -> list[dict[str, Any]]:
    """按配置切分文档，保留来源元数据并生成 chunk_id 与 stable_id。"""

    settings = get_settings()
    size = chunk_size or settings.chunk_size
    overlap = settings.chunk_overlap if chunk_overlap is None else chunk_overlap
    if size <= 0 or overlap < 0 or overlap >= size:
        raise ValueError("chunk_size 必须大于 0，chunk_overlap 必须在 [0, chunk_size) 范围内")

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=size,
        chunk_overlap=overlap,
        separators=["\n\n", "\n", "。", "！", "？", ". ", " ", ""],
    )
    chunks: list[dict[str, Any]] = []
    chunk_id = 0
    for document in documents:
        text = str(document.get("text", "")).strip()
        if not text:
            continue
        for part in splitter.split_text(text):
            clean_part = part.strip()
            if not clean_part:
                continue
            metadata = dict(document.get("metadata", {}))
            metadata["chunk_id"] = chunk_id
            # stable_id 同时包含来源、页码和正文，便于向量库幂等 upsert。
            stable_source = (
                f"{metadata.get('source', '')}|{metadata.get('page', '')}|{clean_part}"
            )
            metadata["stable_id"] = hashlib.md5(
                stable_source.encode("utf-8"), usedforsecurity=False
            ).hexdigest()
            chunks.append({"text": clean_part, "metadata": metadata})
            chunk_id += 1
    return chunks
