"""验证智谱 Embedding-3 和 GLM-5.1 客户端的请求兼容性。"""

from __future__ import annotations

import math

from app.config import Settings
from app.embeddings import ZhipuEmbeddingService
from app.llm_client import ZhipuLLMClient


class FakeResponse:
    """模拟 requests 响应，避免测试调用真实智谱 API。"""

    def __init__(self, data: dict):
        """保存测试预设的 JSON 响应数据。"""

        self._data = data
        self.text = ""

    def raise_for_status(self) -> None:
        """模拟成功响应，不抛出 HTTP 状态异常。"""

        return None

    def json(self) -> dict:
        """返回测试预设的 JSON 对象。"""

        return self._data


def test_zhipu_embedding_3_request_and_normalization(monkeypatch):
    """验证 Embedding-3 请求参数、结果排序和 L2 归一化。"""

    calls: list[dict] = []

    def fake_post(url, headers, json, timeout):
        """记录向量请求并返回乱序的伪向量结果。"""

        calls.append(
            {"url": url, "headers": headers, "json": json, "timeout": timeout}
        )
        return FakeResponse(
            {
                "data": [
                    {"index": 1, "embedding": [0.0, 3.0, 4.0]},
                    {"index": 0, "embedding": [3.0, 4.0, 0.0]},
                ]
            }
        )

    monkeypatch.setattr("app.embeddings.requests.post", fake_post)
    settings = Settings(
        embedding_provider="zhipu",
        embedding_model="embedding-3",
        embedding_batch_size=16,
        embedding_dimensions=1024,
        embedding_api_key="test-key",
        embedding_api_base="https://open.bigmodel.cn/api/paas/v4",
    )

    vectors = ZhipuEmbeddingService(settings).embed_documents(["第一条", "第二条"])

    assert calls[0]["url"].endswith("/api/paas/v4/embeddings")
    assert calls[0]["headers"]["Authorization"] == "Bearer test-key"
    assert calls[0]["json"] == {
        "model": "embedding-3",
        "input": ["第一条", "第二条"],
        "dimensions": 1024,
    }
    assert math.isclose(sum(value * value for value in vectors[0]), 1.0)
    assert vectors[0] == [0.6, 0.8, 0.0]


def test_zhipu_glm_5_1_request(monkeypatch):
    """验证 GLM-5.1 请求地址、鉴权、模型名和思考模式。"""

    calls: list[dict] = []

    def fake_post(url, headers, json, timeout):
        """记录对话请求并返回固定的伪模型答案。"""

        calls.append(
            {"url": url, "headers": headers, "json": json, "timeout": timeout}
        )
        return FakeResponse({"choices": [{"message": {"content": "智谱回答"}}]})

    monkeypatch.setattr("app.llm_client.requests.post", fake_post)
    settings = Settings(
        llm_provider="zhipu",
        llm_model="glm-5.1",
        llm_api_key="test-key",
        llm_api_base="https://open.bigmodel.cn/api/paas/v4",
        llm_temperature=0.2,
        llm_thinking_type="enabled",
    )

    answer = ZhipuLLMClient(settings).chat("系统提示", "用户问题")

    assert answer == "智谱回答"
    assert calls[0]["url"].endswith("/api/paas/v4/chat/completions")
    assert calls[0]["headers"]["Authorization"] == "Bearer test-key"
    assert calls[0]["json"]["model"] == "glm-5.1"
    assert calls[0]["json"]["thinking"] == {"type": "enabled"}
