"""使用确定性意图规则协调计算器、时间工具和知识库 RAG。"""

from __future__ import annotations

import re
from typing import Any

from .rag_service import RAGService
from .tools import calculator_tool, current_time_tool


MATH_EXPRESSION = re.compile(r"(?<!\w)([-+*/().\d\s×÷^]{3,})(?!\w)")


class AgentService:
    """根据问题特征选择一个或多个工具，并合并最终回答。"""

    def __init__(self, rag_service: RAGService | None = None):
        """注入 RAG 服务；未提供时使用默认知识库问答实现。"""

        self.rag_service = rag_service or RAGService()

    def answer(self, question: str, top_k: int | None = None) -> dict[str, Any]:
        """判断计算、时间和知识检索意图，返回答案、引用及工具轨迹。"""

        tool_trace: list[dict[str, str]] = []
        additions: list[str] = []
        references: list[dict[str, Any]] = []
        lower_question = question.lower()

        expression = self._extract_expression(question)
        # 数学工具同时要求“可提取表达式”和“命中计算语义”，降低数字编号误触发。
        wants_calculation = expression is not None and any(
            keyword in lower_question
            for keyword in ("计算", "等于", "多少", "加", "减", "乘", "除", "+", "-", "*", "/")
        )
        wants_time = any(
            keyword in lower_question for keyword in ("现在", "今天", "时间", "几点", "日期")
        )

        if wants_calculation and expression:
            output = calculator_tool.run(expression)
            tool_trace.append({"tool": calculator_tool.name, "input": expression, "output": output})
            additions.append(f"计算结果：{expression} = {output}")

        if wants_time:
            output = current_time_tool.run(question)
            tool_trace.append({"tool": current_time_tool.name, "input": question, "output": output})
            additions.append(f"当前时间：{output}")

        needs_knowledge = self._needs_knowledge(question, expression, wants_time)
        knowledge_answer = ""
        if needs_knowledge:
            # 知识库路径直接复用完整 RAG 流程，以确保回答和引用结构保持一致。
            rag_result = self.rag_service.answer(question, top_k)
            knowledge_answer = rag_result["answer"]
            references = rag_result["references"]
            search_summary = (
                f"检索到 {len(references)} 条相关片段"
                if references
                else "未检索到相关知识库内容"
            )
            tool_trace.insert(
                0,
                {
                    "tool": "knowledge_base_search",
                    "input": question,
                    "output": search_summary,
                },
            )

        parts = [part for part in (knowledge_answer, *additions) if part]
        if not parts:
            parts = ["根据当前资料无法确定"]
        return {"answer": "\n\n".join(parts), "references": references, "tool_trace": tool_trace}

    @staticmethod
    def _extract_expression(question: str) -> str | None:
        """从问题中提取最长的候选数学表达式，没有候选时返回空值。"""

        candidates = [
            match.group(1).strip()
            for match in MATH_EXPRESSION.finditer(question)
            if any(character.isdigit() for character in match.group(1))
        ]
        if not candidates:
            return None
        expression = max(candidates, key=len)
        return expression.strip(" ，。！？?=")

    @staticmethod
    def _needs_knowledge(question: str, expression: str | None, wants_time: bool) -> bool:
        """移除纯工具指令后判断问题是否还包含需要知识库回答的内容。"""

        remainder = question
        if expression:
            remainder = remainder.replace(expression, "")
        for phrase in (
            "帮我",
            "请",
            "计算",
            "等于多少",
            "等于",
            "多少",
            "现在几点",
            "现在时间",
            "当前时间",
            "？",
            "?",
            "。",
        ):
            remainder = remainder.replace(phrase, "")
        if wants_time:
            for phrase in ("现在", "今天", "时间", "几点", "日期"):
                remainder = remainder.replace(phrase, "")
        # strip 字符集合用于消除混合问题中的连接词，避免纯工具问题额外触发 RAG。
        return bool(remainder.strip(" ，、并且和告诉我"))
