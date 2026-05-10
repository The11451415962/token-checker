"""OpenAI Provider - 查询OpenAI平台使用情况和Key有效性。

由于OpenAI的billing API经常变动且需要特定权限，优先调用models.list验证Key有效性。
"""

from __future__ import annotations

from tenacity import retry, stop_after_attempt, wait_exponential

from config import config
from providers.base import BalanceResult, BaseProvider, StatusCode, _to_float


class OpenAIProvider(BaseProvider):
    """OpenAI账户查询Provider。"""

    name = "OpenAI"

    @retry(
        stop=stop_after_attempt(2),
        wait=wait_exponential(multiplier=1, min=1, max=5),
        reraise=False,
    )
    def get_balance(self) -> BalanceResult:
        """查询OpenAI Key有效性和使用情况。

        先尝试billing接口获取余额，失败则降级到models.list验证Key有效性。
        多层异常捕获以应对接口频繁变动。

        Returns:
            BalanceResult: 查询结果。
        """
        import requests

        api_key = config.openai_api_key
        if not api_key:
            return BalanceResult(
                provider=self.name,
                status_code=StatusCode.NO_KEY,
            )

        headers = {"Authorization": f"Bearer {api_key}"}
        model_count = None

        # 先通过models.list验证Key有效性
        try:
            model_resp = requests.get(
                "https://api.openai.com/v1/models",
                headers=headers,
                timeout=10,
            )
            if model_resp.status_code == 401:
                return BalanceResult(
                    provider=self.name,
                    status_code=StatusCode.AUTH_FAILED,
                    error_msg="API Key无效或已过期",
                )
            if model_resp.status_code == 403:
                return BalanceResult(
                    provider=self.name,
                    status_code=StatusCode.AUTH_FAILED,
                    error_msg="无权限访问，Key可能已被吊销",
                )
            model_resp.raise_for_status()
            models = model_resp.json().get("data", [])
            model_count = len(models)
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
                status_code=StatusCode.AUTH_FAILED,
                error_msg=str(e),
            )

        # 尝试获取billing信息（需要管理员权限的Key才有此权限）
        try:
            bill_resp = requests.get(
                "https://api.openai.com/v1/dashboard/billing/subscription",
                headers=headers,
                timeout=10,
            )
            if bill_resp.status_code in (200, 201):
                data = bill_resp.json()
                total = _to_float(data.get("hard_limit_usd"))
                return BalanceResult(
                    provider=self.name,
                    status_code=StatusCode.SUCCESS,
                    total=total,
                    available=total,
                    model_count=model_count,
                )
            elif bill_resp.status_code == 403:
                return BalanceResult(
                    provider=self.name,
                    status_code=StatusCode.LIMITED,
                    error_msg="需在官网查看",
                    model_count=model_count,
                )
            else:
                return BalanceResult(
                    provider=self.name,
                    status_code=StatusCode.LIMITED,
                    error_msg="需在官网查看",
                    model_count=model_count,
                )
        except requests.Timeout:
            return BalanceResult(
                provider=self.name,
                status_code=StatusCode.LIMITED,
                error_msg="Billing接口超时，需在官网查看",
                model_count=model_count,
            )
        except Exception:
            return BalanceResult(
                provider=self.name,
                status_code=StatusCode.LIMITED,
                error_msg="需在官网查看",
                model_count=model_count,
            )
