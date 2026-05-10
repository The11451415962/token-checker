"""Provider自动发现和工厂模块。"""

from __future__ import annotations

from typing import List, Type

from providers.base import BaseProvider


class ProviderFactory:
    """Provider工厂，自动发现并注册所有BaseProvider子类。"""

    @staticmethod
    def get_all() -> List[BaseProvider]:
        """获取所有平台Provider的实例。

        Returns:
            List[BaseProvider]: 按导入顺序排列的Provider实例列表。
        """
        from providers.deepseek import DeepSeekProvider
        from providers.moonshot import MoonshotProvider
        from providers.openai import OpenAIProvider
        from providers.dashscope import DashScopeProvider
        from providers.volcengine import VolcengineProvider
        from providers.gemini import GeminiProvider

        return [
            DeepSeekProvider(),
            MoonshotProvider(),
            OpenAIProvider(),
            DashScopeProvider(),
            VolcengineProvider(),
            GeminiProvider(),
        ]
