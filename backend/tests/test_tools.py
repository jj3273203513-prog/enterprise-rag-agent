"""验证计算器安全求值和当前时间工具的核心行为。"""

import pytest

from app.tools import calculator_tool, current_time_tool


def test_calculator_tool():
    """验证计算器支持基础四则运算和括号优先级。"""

    assert calculator_tool.run("12+8") == "20"
    assert calculator_tool.run("(3+2)*4") == "20"


def test_calculator_rejects_code():
    """验证计算器拒绝函数调用等可能执行任意代码的表达式。"""

    with pytest.raises(ValueError):
        calculator_tool.run("__import__('os').system('echo unsafe')")


def test_current_time_tool():
    """验证时间工具明确返回 Asia/Shanghai 时区。"""

    assert "Asia/Shanghai" in current_time_tool.run("")
