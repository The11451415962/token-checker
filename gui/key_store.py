"""KeyStore - JSON文件持久化存储各平台API Key。

GUI用户通过界面管理密钥，无需手动编辑.env文件。
存储文件 keys.json 位于项目根目录。
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Dict, Optional

# 所有平台对应的存储键名
PLATFORM_KEYS = [
    "deepseek",
    "moonshot",
    "openai",
    "dashscope",
    "gemini",
    "volcengine_ak",
    "volcengine_sk",
]

PLATFORM_LABELS: Dict[str, str] = {
    "deepseek": "DeepSeek",
    "moonshot": "Moonshot (Kimi)",
    "openai": "OpenAI",
    "dashscope": "阿里云 DashScope",
    "gemini": "Google Gemini",
    "volcengine_ak": "火山引擎 AK",
    "volcengine_sk": "火山引擎 SK",
}

# 需要双密钥的平台（如火山引擎需要AK+SK）
DUAL_KEY_PLATFORMS = {"volcengine": ("volcengine_ak", "volcengine_sk")}


class KeyStore:
    """管理API Key的JSON持久化存储。

    自动在项目根目录创建 keys.json 文件，
    提供类型安全的增删改查操作。
    """

    def __init__(self, filepath: Optional[str] = None):
        """初始化KeyStore。

        Args:
            filepath: keys.json的路径，默认为项目根目录下的keys.json。
        """
        if filepath is None:
            filepath = Path(__file__).parent.parent / "keys.json"
        self._filepath = Path(filepath)
        self._keys: Dict[str, str] = {}
        self.load()

    def load(self) -> None:
        """从JSON文件加载所有Key。文件不存在时初始化为空字典。"""
        if self._filepath.exists():
            try:
                with open(self._filepath, "r", encoding="utf-8") as f:
                    self._keys = json.load(f)
            except (json.JSONDecodeError, IOError):
                self._keys = {}
        else:
            self._keys = {}

    def save(self) -> None:
        """将当前Key保存到JSON文件。只保存非空值。"""
        data = {k: v for k, v in self._keys.items() if v}
        with open(self._filepath, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)

    def get(self, platform: str) -> Optional[str]:
        """获取指定平台的API Key。

        Args:
            platform: 平台键名（如 'deepseek', 'openai'）。

        Returns:
            对应的API Key字符串，未设置时返回None。
        """
        return self._keys.get(platform)

    def set(self, platform: str, key: str) -> None:
        """设置指定平台的API Key。

        Args:
            platform: 平台键名。
            key: API Key字符串。
        """
        self._keys[platform] = key
        self.save()

    def delete(self, platform: str) -> None:
        """删除指定平台的API Key。

        Args:
            platform: 平台键名。
        """
        self._keys.pop(platform, None)
        self.save()

    def get_all(self) -> Dict[str, str]:
        """获取所有已配置的Key。

        Returns:
            所有平台Key的字典副本。
        """
        return dict(self._keys)

    def has(self, platform: str) -> bool:
        """检查平台Key是否已配置且非空。

        Args:
            platform: 平台键名。

        Returns:
            已配置且非空返回True。
        """
        return bool(self._keys.get(platform))


# 全局单例
key_store = KeyStore()
