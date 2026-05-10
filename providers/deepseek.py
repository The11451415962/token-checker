"""DeepSeek Provider - 查询DeepSeek平台账户余额。

API文档: https://api.deepseek.com/user/balance
"""

from __future__ import annotations

from tenacity import retry, stop_after_attempt, wait_exponential

from config import config
from providers.base import BalanceResult, BaseProvider, StatusCode, _to_float


class DeepSeekProvider(BaseProvider):
    """DeepSeek余额查询Provider。"""

    name = "DeepSeek"

    @retry(
        stop=stop_after_attempt(2),
        wait=wait_exponential(multiplier=1, min=1, max=5),
        reraise=False,
    )
    def get_balance(self) -> BalanceResult:
        """查询DeepSeek账户余额。

        Returns:
            BalanceResult: 包含余额信息，失败时包含对应状态码。
        """
        import requests

        api_key = config.deepseek_api_key
        if not api_key:
            return BalanceResult(
                provider=self.name,
                status_code=StatusCode.NO_KEY,
            )

        try:
            resp = requests.get(
                "https://api.deepseek.com/user/balance",
                headers={"Authorization": f"Bearer {api_key}"},
                timeout=10,
            )
            if resp.status_code == 401:
                return BalanceResult(
                    provider=self.name,
                    status_code=StatusCode.AUTH_FAILED,
                    error_msg="API Key无效或已过期",
                )
            resp.raise_for_status()
            data = resp.json()

            balance_info = data.get("balance_infos", [{}])[0]
            total = _to_float(balance_info.get("total_balance"))
            topped_up = _to_float(balance_info.get("topped_up_balance"))
            used = topped_up - total

            return BalanceResult(
                provider=self.name,
                status_code=StatusCode.SUCCESS,
                total=total,
                available=total,
                used=used,
                unit=data.get("currency", "CNY"),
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
