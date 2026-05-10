"""Volcengine (豆包) Provider - 使用官方SDK查询账单和资源包。

必须使用volcengine-python-sdk，禁止手写签名算法。
"""

from __future__ import annotations

from tenacity import retry, stop_after_attempt, wait_exponential

from config import config
from providers.base import BalanceResult, BaseProvider, StatusCode, _to_float


class VolcengineProvider(BaseProvider):
    """火山引擎（豆包）余额查询Provider。"""

    name = "Volcengine"

    @retry(
        stop=stop_after_attempt(2),
        wait=wait_exponential(multiplier=1, min=1, max=5),
        reraise=False,
    )
    def get_balance(self) -> BalanceResult:
        """查询火山引擎账户余额。

        使用官方SDK查询账单总览和资源包信息。

        Returns:
            BalanceResult: 包含余额信息。
        """
        ak = config.volcengine_ak
        sk = config.volcengine_sk

        if not ak or not sk:
            return BalanceResult(
                provider=self.name,
                status_code=StatusCode.NO_KEY,
            )

        try:
            from volcengine.billing import BillingService
            import volcengine
        except ImportError:
            return BalanceResult(
                provider=self.name,
                status_code=StatusCode.LIMITED,
                error_msg="需安装volcengine-python-sdk",
            )

        try:
            billing = BillingService()
            billing.set_ak(ak)
            billing.set_sk(sk)

            resp = billing.list_bill_overview_by_prod(
                {
                    "BillingMode": "1",
                    "BillPeriod": "0",
                    "GroupPeriod": "1",
                    "GroupTerm": "0",
                    "Limit": "10",
                    "Offset": "0",
                    "Owner": [ak],
                }
            )
            # SDK返回的可能是response metadata对象
            result = resp if isinstance(resp, dict) else resp.get("Result", {})

            total = _to_float(result.get("RealTotalBill"))
            return BalanceResult(
                provider=self.name,
                status_code=StatusCode.SUCCESS,
                total=None,
                available=None,
                used=total,
                unit="CNY",
                error_msg="账单总览" if total > 0 else "暂无消费",
            )
        except volcengine.exceptions.VolcEngineError as e:
            return BalanceResult(
                provider=self.name,
                status_code=StatusCode.AUTH_FAILED,
                error_msg=f"AK/SK配置错误: {e}",
            )
        except Exception as e:
            return BalanceResult(
                provider=self.name,
                status_code=StatusCode.NETWORK_ERROR,
                error_msg=str(e),
            )
