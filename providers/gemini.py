"""Google Gemini Provider - 查询Gemini模型列表验证Key有效性。

Gemini无公开余额查询API，免费版受速率限制，付费版需在GCP控制台查看。
"""

from __future__ import annotations

from tenacity import retry, stop_after_attempt, wait_exponential

from config import config
from providers.base import BalanceResult, BaseProvider, StatusCode


class GeminiProvider(BaseProvider):
    """Google Gemini Provider。"""

    name = "Gemini"

    @retry(
        stop=stop_after_attempt(2),
        wait=wait_exponential(multiplier=1, min=1, max=5),
        reraise=False,
    )
    def get_balance(self) -> BalanceResult:
        """查询Gemini Key有效性。

        通过models.list接口验证Key，无余额查询API。

        Returns:
            BalanceResult: 包含模型数量，余额显示需在GCP查看。
        """
        import requests

        api_key = config.gemini_api_key
        if not api_key:
            return BalanceResult(
                provider=self.name,
                status_code=StatusCode.NO_KEY,
            )

        try:
            resp = requests.get(
                "https://generativelanguage.googleapis.com/v1beta/models",
                headers={"x-goog-api-key": api_key},
                params={"key": api_key},
                timeout=10,
            )
            if resp.status_code in (401, 403):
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
            models = data.get("models", [])
            model_count = len(models)

            return BalanceResult(
                provider=self.name,
                status_code=StatusCode.LIMITED,
                error_msg="免费版受速率限制，付费版需在GCP查看",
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
