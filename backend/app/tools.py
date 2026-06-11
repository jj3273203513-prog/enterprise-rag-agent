"""定义 Agent 可调用的计算器、当前时间和知识库检索工具。"""

from __future__ import annotations

import ast
import operator
from abc import ABC, abstractmethod
from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

from pydantic import BaseModel, Field

from .config import get_settings
from .vectorstores import get_vector_store


class TextInput(BaseModel):
    """定义所有文本工具共用的单字符串输入结构。"""

    input: str = Field(min_length=1)


class BaseTool(ABC):
    """约束工具名称、描述、参数结构和同步执行方法。"""

    name: str
    description: str
    args_schema: type[BaseModel] = TextInput

    @abstractmethod
    def run(self, value: str) -> str:
        """执行工具并返回可展示的字符串结果。"""

        raise NotImplementedError

    def info(self) -> dict[str, Any]:
        """返回前端和工具列表接口需要的工具元信息。"""

        return {
            "name": self.name,
            "description": self.description,
            "args_schema": self.args_schema.model_json_schema(),
        }


class CalculatorTool(BaseTool):
    """安全计算只包含数字和白名单运算符的数学表达式。"""

    name = "calculator"
    description = "计算仅包含数字、括号和加减乘除/乘方的数学表达式。"
    _operators = {
        ast.Add: operator.add,
        ast.Sub: operator.sub,
        ast.Mult: operator.mul,
        ast.Div: operator.truediv,
        ast.FloorDiv: operator.floordiv,
        ast.Mod: operator.mod,
        ast.Pow: operator.pow,
        ast.USub: operator.neg,
        ast.UAdd: operator.pos,
    }

    def run(self, value: str) -> str:
        """规范化常见运算符并解析表达式，非法内容会抛出业务异常。"""

        expression = value.strip().replace("×", "*").replace("÷", "/").replace("^", "**")
        try:
            tree = ast.parse(expression, mode="eval")
            result = self._evaluate(tree.body)
            if isinstance(result, float) and result.is_integer():
                result = int(result)
            return str(result)
        except (ValueError, TypeError, ZeroDivisionError, SyntaxError, OverflowError) as exc:
            raise ValueError(f"无效数学表达式：{exc}") from exc

    def _evaluate(self, node: ast.AST) -> float:
        """递归求值经过白名单检查的 Python AST 节点。"""

        # 不使用 eval，避免表达式执行函数调用、属性访问或任意 Python 代码。
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return node.value
        if isinstance(node, ast.BinOp) and type(node.op) in self._operators:
            left = self._evaluate(node.left)
            right = self._evaluate(node.right)
            if isinstance(node.op, ast.Pow) and abs(right) > 100:
                raise ValueError("指数过大")
            return self._operators[type(node.op)](left, right)
        if isinstance(node, ast.UnaryOp) and type(node.op) in self._operators:
            return self._operators[type(node.op)](self._evaluate(node.operand))
        raise ValueError("表达式包含不允许的内容")


class CurrentTimeTool(BaseTool):
    """返回固定为 Asia/Shanghai 时区的当前日期和时间。"""

    name = "current_time"
    description = "返回当前日期、时间和时区。"

    def run(self, value: str = "") -> str:
        """获取当前北京时间；输入仅用于满足统一工具接口。"""

        now = datetime.now(ZoneInfo("Asia/Shanghai"))
        return now.strftime("%Y-%m-%d %H:%M:%S Asia/Shanghai")


class KnowledgeBaseSearchTool(BaseTool):
    """直接检索向量库，并返回适合调试和工具展示的片段摘要。"""

    name = "knowledge_base_search"
    description = "从企业知识库检索与输入问题最相关的文本片段。"

    def run(self, value: str) -> str:
        """按默认 Top-K 搜索知识库，并将结果压缩为文本摘要。"""

        results = get_vector_store().search(value, get_settings().top_k)
        if not results:
            return "未检索到相关知识库内容。"
        return "\n\n".join(
            f"[{index}] {item['metadata'].get('file_name', '未知文件')} "
            f"(score={item['score']:.4f})：{item['text'][:300]}"
            for index, item in enumerate(results, start=1)
        )


calculator_tool = CalculatorTool()
current_time_tool = CurrentTimeTool()
knowledge_base_search_tool = KnowledgeBaseSearchTool()


def get_tools() -> dict[str, BaseTool]:
    """返回以工具名称为键的当前可用工具注册表。"""

    return {
        calculator_tool.name: calculator_tool,
        current_time_tool.name: current_time_tool,
        knowledge_base_search_tool.name: knowledge_base_search_tool,
    }
