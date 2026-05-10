"""Aliyun DashScope Provider - 查询DashScope模型列表验证Key有效性。

DashScope无公开余额查询API，只能通过模型列表接口验证Key有效性。
"""

from __future__ import annotations

from tenacity import retry, stop_after_attempt, wait_exponential

from config import config
from providers.base import BalanceResult, BaseProvider, StatusCode


class DashScopeProvider(BaseProvider):
    """阿里云DashScope Provider。"""

    name = "DashScope"

    @retry(
        stop=stop_after_attempt(2),
        wait=wait_exponential(multiplier=1, min=1, max=5),
        reraise=False,
    )
    def get_balance(self) -> BalanceResult:
        """查询DashScope Key有效性。

        通过调用模型列表接口验证Key是否有效。

        Returns:
            BalanceResult: 包含模型数量，余额显示需在控制台查看。
        """
        import requests

        api_key = config.dashscope_api_key
        if not api_key:
            return BalanceResult(
                provider=self.name,
                status_code=StatusCode.NO_KEY,
            )

        try:
            resp = requests.get(
                "https://dashscope.aliyuncs.com/compatible-mode/v1/models",
                headers={"Authorization": f"Bearer {api_key}"},
                timeout=10,
            )
            if resp.status_code == 401:
                return BalanceResult(
                    provider=self.name,
                    status_code=StatusCode.AUTH_FAILED,
                    error_msg="API Key无效或已过期",
                )
            if resp.status_code == 400:
                return BalanceResult(
                    provider=self.name,
                    status_code=StatusCode.AUTH_FAILED,
                    error_msg="API Key格式错误",
                )
            resp.raise_for_status()
            data = resp.json()
            models = data.get("data", data) if isinstance(data, dict) else []
            model_count = len(models) if isinstance(models, list) else None

            return BalanceResult(
                provider=self.name,
                status_code=StatusCode.LIMITED,
                error_msg="请在阿里云控制台查看",
                model_count=model_count,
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
