"""QueryWorker - 后台查询线程，非阻塞执行API余额查询。

使用QThread避免冻结GUI，通过信号将结果实时传回主线程。
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import List

from PyQt5.QtCore import QThread, pyqtSignal

from config import Config, reload_config
from providers.base import BalanceResult, StatusCode
from providers import ProviderFactory


class QueryWorker(QThread):
    """后台查询工作线程。

    在独立线程中执行所有API查询，通过Qt信号通知主线程更新UI。
    支持全量查询和单平台查询。

    Signals:
        progress: 查询进度 (current, total, platform_name)
        result_ready: 单平台查询完成
        all_done: 全部查询完成 (elapsed_seconds, results_count)
    """

    progress = pyqtSignal(int, int, str)
    result_ready = pyqtSignal(BalanceResult)
    all_done = pyqtSignal(float, int)

    def __init__(
        self,
        platform_names: List[str] | None = None,
        parent=None,
    ):
        """初始化查询Worker。

        Args:
            platform_names: 要查询的平台名列表，None表示查询全部。
            parent: Qt父对象。
        """
        super().__init__(parent)
        self._platform_names = platform_names

    def run(self) -> None:
        """执行查询任务（在后台线程中运行）。

        重新加载配置以确保使用最新的Key，
        使用线程池并发请求，通过信号发送每个结果。
        """
        import time

        # GUI模式：优先使用KeyStore
        reload_config(use_key_store=True)

        providers = ProviderFactory.get_all()

        # 过滤出要查询的Provider
        if self._platform_names:
            providers = [p for p in providers if p.name in self._platform_names]

        total = len(providers)
        completed = 0
        start = time.monotonic()

        with ThreadPoolExecutor(max_workers=6) as executor:
            futures = {}
            for p in providers:
                future = executor.submit(p.get_balance)
                futures[future] = p.name

            for future in as_completed(futures):
                name = futures[future]
                try:
                    result = future.result(timeout=15)
                except Exception as e:
                    result = BalanceResult(
                        provider=name,
                        status_code=StatusCode.NETWORK_ERROR,
                        error_msg=str(e),
                    )
                completed += 1
                self.progress.emit(completed, total, name)
                self.result_ready.emit(result)

        elapsed = time.monotonic() - start
        self.all_done.emit(elapsed, total)
