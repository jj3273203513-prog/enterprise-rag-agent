"""验证基础健康检查和工具 API 的公开行为。"""

from fastapi.testclient import TestClient

from app.main import app


def test_health():
    """验证健康检查返回 200 状态和正常运行标识。"""

    with TestClient(app) as client:
        response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_tools_list_and_calculator():
    """验证工具列表包含三类工具，并可通过 API 计算 12+8。"""

    with TestClient(app) as client:
        list_response = client.get("/api/tools")
        calculator_response = client.post(
            "/api/tools/test", json={"tool": "calculator", "input": "12+8"}
        )

    assert list_response.status_code == 200
    names = {item["name"] for item in list_response.json()["tools"]}
    assert {"calculator", "current_time", "knowledge_base_search"} <= names
    assert calculator_response.status_code == 200
    assert calculator_response.json()["output"] == "20"
