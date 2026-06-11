"""封装 Mock 与智谱 GLM-5.1 等 OpenAI-compatible 对话模型调用。"""

from __future__ import annotations

from abc import ABC, abstractmethod
from functools import lru_cache

import requests

from .config import Settings, get_settings


MOCK_ANSWER = (
    "这是 Mock LLM 回答。你已经成功跑通了 RAG 流程。"
    "请配置 ZHIPU_API_KEY 并启用智谱 GLM-5.1 后获得真实答案。"
)


class LLMClient(ABC):
    """定义接收系统提示和用户提示的同步对话接口。"""

    @abstractmethod
    def chat(self, system_prompt: str, user_prompt: str) -> str:
        """调用模型并返回最终文本答案。"""

        raise NotImplementedError


class MockLLMClient(LLMClient):
    """返回固定回答，用于无 API Key 的流程验证。"""

    def chat(self, system_prompt: str, user_prompt: str) -> str:
        """忽略提示内容并返回固定的 Mock 成功信息。"""

        return MOCK_ANSWER


class OpenAICompatibleLLMClient(LLMClient):
    """调用采用 OpenAI Chat Completions 格式的同步对话服务。"""

    def __init__(self, settings: Settings):
        """校验模型、端点和密钥等远程调用必需配置。"""

        missing = [
            name
            for name, value in (
                ("LLM_API_KEY", settings.llm_api_key),
                ("LLM_API_BASE", settings.llm_api_base),
                ("LLM_MODEL", settings.llm_model),
            )
            if not value
        ]
        if missing:
            hint = (
                "推荐只配置 ZHIPU_API_KEY。"
                if settings.llm_provider == "zhipu"
                else "请配置对应的 OpenAI-compatible 服务参数。"
            )
            raise ValueError(
                f"真实 LLM 模式缺少配置：{', '.join(missing)}。{hint}"
            )
        self.settings = settings

    def chat(self, system_prompt: str, user_prompt: str) -> str:
        """发送非流式对话请求，并提取首个候选答案。"""

        url = f"{self.settings.llm_api_base.rstrip('/')}/chat/completions"
        payload = {
            "model": self.settings.llm_model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": self.settings.llm_temperature,
        }
        if self.settings.llm_provider == "zhipu":
            if self.settings.llm_thinking_type not in {"enabled", "disabled"}:
                raise ValueError("LLM_THINKING_TYPE 仅支持 enabled 或 disabled")
            # thinking 是智谱扩展字段，只在 zhipu provider 下发送以保持通用兼容性。
            payload["thinking"] = {"type": self.settings.llm_thinking_type}
        try:
            response = requests.post(
                url,
                headers={
                    "Authorization": f"Bearer {self.settings.llm_api_key}",
                    "Content-Type": "application/json",
                },
                json=payload,
                timeout=30,
            )
            response.raise_for_status()
            return response.json()["choices"][0]["message"]["content"].strip()
        except Exception as exc:
            detail = getattr(getattr(exc, "response", None), "text", "")
            provider = "智谱 GLM-5.1" if self.settings.llm_provider == "zhipu" else "LLM API"
            raise RuntimeError(f"{provider} 请求失败：{exc} {detail}".strip()) from exc


class ZhipuLLMClient(OpenAICompatibleLLMClient):
    """通过智谱官方兼容端点调用 GLM 系列模型。"""


@lru_cache
def get_llm_client() -> LLMClient:
    """根据配置创建并缓存 Mock、智谱或通用兼容 LLM 客户端。"""

    settings = get_settings()
    if settings.llm_provider == "mock":
        return MockLLMClient()
    if settings.llm_provider == "zhipu":
        return ZhipuLLMClient(settings)
    if settings.llm_provider in {"openai", "openai_compatible"}:
        return OpenAICompatibleLLMClient(settings)
    raise ValueError(f"未知 LLM_PROVIDER：{settings.llm_provider}")
