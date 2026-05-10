"""抽象基类模块 - 定义所有Provider的接口契约。

使用策略模式，所有平台Provider继承自BaseProvider并实现get_balance方法。
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional


class StatusCode(Enum):
    """余额查询状态码枚举。

    Attributes:
        SUCCESS: Key有效且成功获取余额。
        LIMITED: Key有效但余额查询需在官网查看。
        NO_KEY: 环境变量未配置API Key。
        AUTH_FAILED: API Key无效或已过期。
        TIMEOUT: 请求超时。
        NETWORK_ERROR: 网络连接失败。
    """

    SUCCESS = "success"
    LIMITED = "limited"
    NO_KEY = "no_key"
    AUTH_FAILED = "auth_failed"
    TIMEOUT = "timeout"
    NETWORK_ERROR = "network_error"


# 状态码对应的富文本样式映射
STATUS_STYLE_MAP = {
    StatusCode.SUCCESS: "bold green",
    StatusCode.LIMITED: "bold yellow",
    StatusCode.NO_KEY: "dim",
    StatusCode.AUTH_FAILED: "bold red",
    StatusCode.TIMEOUT: "orange1",
    StatusCode.NETWORK_ERROR: "bold red",
}

# 状态码对应的emoji和显示文本
STATUS_DISPLAY_MAP = {
    StatusCode.SUCCESS: "✅ 正常",
    StatusCode.LIMITED: "⚠️ 受限",
    StatusCode.NO_KEY: "❌ 无Key",
    StatusCode.AUTH_FAILED: "🔑 鉴权失败",
    StatusCode.TIMEOUT: "⏱️ 超时",
    StatusCode.NETWORK_ERROR: "🌐 网络错误",
}


@dataclass
class BalanceResult:
    """余额查询结果数据类。

    Attributes:
        provider: 平台名称。
        status_code: 查询状态码。
        status_text: 状态文本描述。
        total: 总余额（美元）。
        available: 可用余额（美元）。
        used: 已用金额或Token数。
        unit: 货币单位，默认USD。
        model_count: 支持的模型数量，用于验证Key有效性。
        error_msg: 错误信息描述。
    """

    provider: str
    status_code: StatusCode
    status_text: str = ""
    total: Optional[float] = None
    available: Optional[float] = None
    used: Optional[float] = None
    unit: str = "USD"
    model_count: Optional[int] = None
    error_msg: Optional[str] = None

    def __post_init__(self):
        if not self.status_text:
            self.status_text = STATUS_DISPLAY_MAP.get(self.status_code, "")


def _to_float(val: object, default: float = 0.0) -> float:
    """安全地将API返回的余额值转为float。

    处理API可能返回的字符串、数字、None、空字符串等各种类型。

    Args:
        val: 待转换的值，可能是 str / int / float / None。
        default: 转换失败或无值时的默认值。

    Returns:
        float: 转换后的浮点数。
    """
    if val is None:
        return default
    if isinstance(val, bool):
        return default
    if isinstance(val, (int, float)):
        return float(val)
    if isinstance(val, str):
        stripped = val.strip()
        if not stripped:
            return default
        try:
            return float(stripped)
        except ValueError:
            return default
    return default


class BaseProvider(ABC):
    """余额查询Provider抽象基类。

    所有平台Provider必须继承此类并实现get_balance方法。
    子类需设置name属性作为平台标识名。
    """

    name: str = ""

    @abstractmethod
    def get_balance(self) -> BalanceResult:
        """查询平台余额。

        Returns:
            BalanceResult: 包含余额信息的数据对象。所有异常必须在方法内部捕获，
            通过返回对应的StatusCode表示失败原因。
        """
        ...
