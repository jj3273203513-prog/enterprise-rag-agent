"""验证 RAG Prompt 包含约束、问题和结构化引用信息。"""

from app.rag_service import build_rag_prompt


def test_prompt_contains_question_rules_and_reference():
    """验证 Prompt 保留用户问题、资料不足规则和切片来源。"""

    prompt = build_rag_prompt(
        "项目目标是什么？",
        [
            {
                "text": "项目用于企业知识库问答。",
                "metadata": {"file_name": "readme.md", "page": 1, "chunk_id": 3},
                "score": 0.91,
            }
        ],
    )

    assert "项目目标是什么？" in prompt
    assert "根据当前资料无法确定" in prompt
    assert "[1] 来源：readme.md" in prompt
    assert "chunk_id：3" in prompt
