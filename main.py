#!/usr/bin/env python3
"""AI Token & 余额聚合查询器 - 一键查询6大AI平台账户余额。

并发查询所有平台，使用rich库输出精美的终端表格，
单个平台失败绝不影响整体运行。
"""

from __future__ import annotations

import sys
import time
from concurrent.futures import Future, ThreadPoolExecutor, as_completed
from typing import Dict, List, Tuple

# Windows终端兼容UTF-8 emoji输出
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from rich.console import Console
from rich.table import Table
from rich.text import Text

from providers.base import (
    STATUS_DISPLAY_MAP,
    STATUS_STYLE_MAP,
    BalanceResult,
    StatusCode,
)
from providers import ProviderFactory

console = Console()


def fmt_amount(val: float | None) -> str:
    """格式化金额为固定两位小数字符串。

    Args:
        val: 金额值，None时返回"-"。

    Returns:
        str: 格式化后的金额字符串，保留两位小数。
    """
    if val is None:
        return "-"
    return f"{val:.2f}"


def fmt_used(result: BalanceResult) -> str:
    """格式化已用/Token列。

    Args:
        result: 余额查询结果。

    Returns:
        str: 格式化后的文本。
    """
    if result.status_code != StatusCode.SUCCESS:
        return result.error_msg or "-"
    if result.used is not None:
        return f"{result.used:.2f} {result.unit}"
    return "-"


def fmt_model_count(count: int | None) -> str:
    """格式化模型数列。

    Args:
        count: 模型数量，None时返回"-"。

    Returns:
        str: 格式化后的文本。
    """
    if count is None:
        return "-"
    return str(count)


def format_status_cell(result: BalanceResult) -> Text:
    """根据状态码生成带颜色的状态文本。

    Args:
        result: 余额查询结果。

    Returns:
        Text: 富文本对象。
    """
    display = STATUS_DISPLAY_MAP.get(result.status_code, "未知")
    style = STATUS_STYLE_MAP.get(result.status_code, "")
    return Text(display, style=style)


def build_table(results: List[BalanceResult]) -> Table:
    """构建rich表格。

    Args:
        results: 所有平台的查询结果列表。

    Returns:
        Table: 配置好的rich表格对象。
    """
    table = Table(
        title="💰 AI平台余额概览",
        title_style="bold cyan",
        border_style="blue",
        header_style="bold white",
    )

    table.add_column("平台", style="bold", width=14, no_wrap=True)
    table.add_column("状态", width=14)
    table.add_column("总额度", justify="right", width=12)
    table.add_column("可用余额", justify="right", width=14)
    table.add_column("已用 / 状态说明", width=28)
    table.add_column("模型数", justify="right", width=8)

    for r in results:
        status = format_status_cell(r)

        total_str = fmt_amount(r.total) if r.status_code == StatusCode.SUCCESS else "-"
        avail_str = (
            fmt_amount(r.available) if r.status_code == StatusCode.SUCCESS else "-"
        )
        used_str = fmt_used(r)
        models_str = fmt_model_count(r.model_count)

        table.add_row(
            r.provider,
            status,
            total_str,
            avail_str,
            used_str,
            models_str,
        )

    return table


def build_summary(results: List[BalanceResult], elapsed: float) -> None:
    """输出统计摘要信息。

    Args:
        results: 所有平台的查询结果列表。
        elapsed: 总查询耗时（秒）。
    """
    counts: Dict[StatusCode, int] = {}
    for r in results:
        counts[r.status_code] = counts.get(r.status_code, 0) + 1

    parts: List[str] = []
    if StatusCode.SUCCESS in counts:
        parts.append(f"{counts[StatusCode.SUCCESS]}个正常")
    if StatusCode.LIMITED in counts:
        parts.append(f"{counts[StatusCode.LIMITED]}个受限")
    if StatusCode.NO_KEY in counts:
        parts.append(f"{counts[StatusCode.NO_KEY]}个无Key")
    if StatusCode.AUTH_FAILED in counts:
        parts.append(f"{counts[StatusCode.AUTH_FAILED]}个鉴权失败")
    if StatusCode.TIMEOUT in counts:
        parts.append(f"{counts[StatusCode.TIMEOUT]}个超时")
    if StatusCode.NETWORK_ERROR in counts:
        parts.append(f"{counts[StatusCode.NETWORK_ERROR]}个网络错误")

    summary = f"📊 总计: {len(results)}个平台，{', '.join(parts)}"
    timing = f"⏱️  查询耗时: {elapsed:.2f}秒"

    console.print()
    console.print(Text(summary, style="bold"))
    console.print(Text(timing, style="dim"))


def query_all() -> Tuple[List[BalanceResult], float]:
    """并发查询所有平台余额。

    使用ThreadPoolExecutor并发请求6个平台接口，
    通过as_completed收集结果，单个失败不影响整体。

    Returns:
        Tuple[List[BalanceResult], float]: 查询结果列表和耗时（秒）。
    """
    providers = ProviderFactory.get_all()
    results: List[BalanceResult] = []

    start = time.monotonic()

    with ThreadPoolExecutor(max_workers=6) as executor:
        future_to_provider: Dict[Future[BalanceResult], str] = {}
        for p in providers:
            future = executor.submit(p.get_balance)
            future_to_provider[future] = p.name

        for future in as_completed(future_to_provider):
            name = future_to_provider[future]
            try:
                result = future.result(timeout=15)
                results.append(result)
            except Exception as e:
                results.append(
                    BalanceResult(
                        provider=name,
                        status_code=StatusCode.NETWORK_ERROR,
                        error_msg=str(e),
                    )
                )

    # 保持与providers相同的顺序
    order = {p.name: i for i, p in enumerate(providers)}
    results.sort(key=lambda r: order.get(r.provider, 999))

    elapsed = time.monotonic() - start
    return results, elapsed


def main() -> None:
    """入口函数：并发查询 -> 渲染表格 -> 输出摘要。"""
    console.print()

    results, elapsed = query_all()
    table = build_table(results)
    console.print(table)
    build_summary(results, elapsed)
    console.print()


if __name__ == "__main__":
    main()
