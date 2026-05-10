"""Moonshot (Kimi) Provider - 查询Moonshot平台账户余额。

API文档: https://api.moonshot.cn/v1/users/me/balance
"""

from __future__ import annotations

from tenacity import retry, stop_after_attempt, wait_exponential

from config import config
from providers.base import BalanceResult, BaseProvider, StatusCode, _to_float


class MoonshotProvider(BaseProvider):
    """Moonshot (Kimi) 余额查询Provider。"""

    name = "Moonshot"

    @retry(
        stop=stop_after_attempt(2),
        wait=wait_exponential(multiplier=1, min=1, max=5),
        reraise=False,
    )
    def get_balance(self) -> BalanceResult:
        """查询Moonshot账户余额。

        Returns:
            BalanceResult: 包含available_balance等信息。
        """
        import requests

        api_key = config.moonshot_api_key
        if not api_key:
            return BalanceResult(
                provider=self.name,
                status_code=StatusCode.NO_KEY,
            )

        try:
            resp = requests.get(
                "https://api.moonshot.cn/v1/users/me/balance",
                headers={"Authorization": f"Bearer {api_key}"},
                timeout=10,
            )
            if resp.status_code == 401:
                return BalanceResult(
                    provider=self.name,
                    status_code=StatusCode.AUTH_FAILED,
                    error_msg="API Key无效或已过期",
                )
            if resp.status_code == 403:
                return BalanceResult(
                    provider=self.name,
                    status_code=StatusCode.AUTH_FAILED,
                    error_msg="无权限访问",
                )
            resp.raise_for_status()
            data = resp.json()

            voucher = _to_float(data.get("voucher_balance"))
            cash = _to_float(data.get("cash_balance"))
            total = voucher + cash
            available_val = _to_float(data.get("available_balance"), total)

            return BalanceResult(
                provider=self.name,
                status_code=StatusCode.SUCCESS,
                total=total,
                available=available_val,
                used=max(0.0, total - available_val),
                unit="CNY",
            )
        except requests.Timeout:
            return BalanceResult(
                provider=self.name,
                status_code=StatusCode.TIMEOUT,
                error_msg="请求超时",
            )
        except requests.ConnectionError:
            return BalanceResult(
                provider=self.name,
                status_code=StatusCode.NETWORK_ERROR,
                error_msg="网络连接失败",
            )
        except Exception as e:
            return BalanceResult(
                provider=self.name,
                status_code=StatusCode.NETWORK_ERROR,
                error_msg=str(e),
            )
