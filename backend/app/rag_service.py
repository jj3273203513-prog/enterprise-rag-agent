"""实现知识库检索、Prompt 构造、模型回答和引用整理流程。"""

from __future__ import annotations

import json
from typing import Any

from .config import get_settings
from .llm_client import LLMClient, get_llm_client
from .vectorstores import VectorStoreService, get_vector_store


SYSTEM_PROMPT = "你是一个严谨的企业知识库问答助手。请严格基于参考资料回答问题。"


def build_rag_prompt(question: str, results: list[dict[str, Any]]) -> str:
    """将用户问题和检索片段组织为带编号引用的严格 RAG Prompt。"""

    references = []
    for index, result in enumerate(results, start=1):
        metadata = result["metadata"]
        references.append(
            "\n".join(
                [
                    f"[{index}] 来源：{metadata.get('file_name', metadata.get('source', '未知'))}，"
                    f"页码：{metadata.get('page', '无')}，"
                    f"chunk_id：{metadata.get('chunk_id', 0)}，"
                    f"相似度：{result['score']:.4f}",
                    f"内容：{result['text']}",
                ]
            )
        )
    return f"""你是一个严谨的企业知识库问答助手。请严格基于参考资料回答问题。

要求：
1. 只能使用参考资料中的信息。
2. 如果资料不足，请回答“根据当前资料无法确定”。
3. 回答中尽量使用引用编号，例如 [1]、[2]。
4. 不要编造参考资料中不存在的内容。
5. 回答要清晰、简洁、结构化。

用户问题：
{question}

参考资料：
{chr(10).join(references)}

请输出：
答案：
引用："""


class RAGService:
    """协调向量检索和 LLM 调用，返回答案及结构化引用。"""

    def __init__(
        self,
        vector_store: VectorStoreService | None = None,
        llm_client: LLMClient | None = None,
    ):
        """接收可替换的向量库和 LLM，便于测试或自定义实现。"""

        self.vector_store = vector_store
        self.llm_client = llm_client

    def answer(self, question: str, top_k: int | None = None) -> dict[str, Any]:
        """检索相关切片并生成回答；无结果时不会调用 LLM。"""

        settings = get_settings()
        store = self.vector_store or get_vector_store()
        raw_results = store.search(question, top_k or settings.top_k)
        results = [
            result for result in raw_results if result["score"] >= settings.score_threshold
        ]
        if not results:
            # 没有可靠上下文时直接返回固定答案，可避免模型脱离资料自行编造。
            return {"answer": "根据当前资料无法确定", "references": []}

        # 敏感条目只用于提示用户存在匹配记录，绝不进入 LLM Prompt。
        prompt_results = [
            result for result in results if not bool(result.get("metadata", {}).get("is_sensitive"))
        ]
        sensitive_results = [
            result for result in results if bool(result.get("metadata", {}).get("is_sensitive"))
        ]
        if prompt_results:
            prompt = build_rag_prompt(question, prompt_results)
            answer = (self.llm_client or get_llm_client()).chat(SYSTEM_PROMPT, prompt)
        else:
            answer = "找到相关敏感信息，请通过下方敏感信息卡片确认查看。"

        ordered_results = prompt_results + sensitive_results
        references = []
        for index, result in enumerate(ordered_results, start=1):
            metadata = result["metadata"]
            item_type = str(metadata.get("item_type", "file"))
            is_sensitive = bool(metadata.get("is_sensitive", False))
            tags = json.loads(str(metadata.get("tags_json", "[]")))
            references.append(
                {
                    "id": index,
                    "file_name": str(metadata.get("file_name", "未知文件")),
                    "source": str(metadata.get("source", metadata.get("file_name", ""))),
                    "page": metadata.get("page"),
                    "chunk_id": int(metadata.get("chunk_id", 0)),
                    "score": round(float(result["score"]), 4),
                    "text_preview": (
                        "这是敏感信息，默认隐藏"
                        if is_sensitive
                        else result["text"][:240]
                    ),
                    "item_type": item_type,
                    "knowledge_item_id": metadata.get("knowledge_item_id"),
                    "title": metadata.get("title"),
                    "note": metadata.get("note"),
                    "tags": tags,
                    "preview_url": metadata.get("preview_url"),
                    "is_sensitive": is_sensitive,
                    "masked": is_sensitive,
                }
            )
        return {"answer": answer, "references": references}
