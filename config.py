"""配置管理模块 - 从环境变量和KeyStore加载各平台API Key。

提供类型安全的配置访问，优先级：KeyStore (GUI) > 环境变量 > .env文件。
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Optional

from dotenv import load_dotenv

load_dotenv()


@dataclass
class Config:
    """应用配置，存储所有平台的API Key。"""

    deepseek_api_key: Optional[str] = None
    moonshot_api_key: Optional[str] = None
    openai_api_key: Optional[str] = None
    dashscope_api_key: Optional[str] = None
    volcengine_ak: Optional[str] = None
    volcengine_sk: Optional[str] = None
    gemini_api_key: Optional[str] = None

    @classmethod
    def from_env(cls) -> "Config":
        """从环境变量加载配置。

        Returns:
            Config: 包含所有环境变量中API Key的配置对象。
        """
        return cls(
            deepseek_api_key=os.getenv("DEEPSEEK_API_KEY"),
            moonshot_api_key=os.getenv("MOONSHOT_API_KEY"),
            openai_api_key=os.getenv("OPENAI_API_KEY"),
            dashscope_api_key=os.getenv("DASHSCOPE_API_KEY"),
            volcengine_ak=os.getenv("VOLCENGINE_AK"),
            volcengine_sk=os.getenv("VOLCENGINE_SK"),
            gemini_api_key=os.getenv("GEMINI_API_KEY"),
        )

    @classmethod
    def from_key_store(cls, key_store: object | None = None) -> "Config":
        """从KeyStore加载配置，环境变量作为后备。

        GUI模式下优先使用KeyStore中的密钥，缺失时回退到环境变量。
        CLI模式仍可使用from_env()。

        Args:
            key_store: KeyStore实例，为None时尝试延迟导入全局单例。

        Returns:
            Config: 合并后的配置对象。
        """
        if key_store is None:
            try:
                from gui.key_store import key_store as ks
            except ImportError:
                ks = None
        else:
            ks = key_store

        def _get(store_key: str, env_key: str) -> Optional[str]:
            if ks is not None:
                val = ks.get(store_key)
                if val:
                    return val
            return os.getenv(env_key)

        return cls(
            deepseek_api_key=_get("deepseek", "DEEPSEEK_API_KEY"),
            moonshot_api_key=_get("moonshot", "MOONSHOT_API_KEY"),
            openai_api_key=_get("openai", "OPENAI_API_KEY"),
            dashscope_api_key=_get("dashscope", "DASHSCOPE_API_KEY"),
            volcengine_ak=_get("volcengine_ak", "VOLCENGINE_AK"),
            volcengine_sk=_get("volcengine_sk", "VOLCENGINE_SK"),
            gemini_api_key=_get("gemini", "GEMINI_API_KEY"),
        )


# 全局单例配置（CLI模式默认使用环境变量）
config = Config.from_env()


def reload_config(use_key_store: bool = False) -> Config:
    """重新加载全局配置（原地更新，确保所有引用生效）。

    所有Provider在模块级别通过 `from config import config` 持有引用，
    创建新对象不会更新它们的引用。必须原地修改现有对象的属性。

    Args:
        use_key_store: 是否优先使用KeyStore（GUI模式）。

    Returns:
        Config: 更新后的配置对象（与全局config同一对象）。
    """
    new_cfg = Config.from_key_store() if use_key_store else Config.from_env()
    # 原地更新属性，确保所有 `from config import config` 的引用都生效
    config.__dict__.update(new_cfg.__dict__)
    return config
