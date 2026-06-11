"""提供 Agent 工具列表和单工具调试接口。"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from ..schemas import ToolTestRequest
from ..tools import get_tools


router = APIRouter(prefix="/api/tools", tags=["tools"])


@router.get("")
def list_available_tools():
    """返回当前已注册工具及其参数 JSON Schema。"""

    return {"tools": [tool.info() for tool in get_tools().values()]}


@router.post("/test")
def test_tool(request: ToolTestRequest):
    """执行指定工具并返回结构化输入输出，错误转为 400 响应。"""

    tool = get_tools()[request.tool]
    try:
        return {
            "tool": tool.name,
            "input": request.input,
            "output": tool.run(request.input),
        }
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
