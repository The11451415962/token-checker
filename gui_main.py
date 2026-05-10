#!/usr/bin/env python3
"""AI余额查询器 GUI - PyQt5桌面应用入口。

提供密钥管理、一键查询全部/单平台、颜色状态表格、进度条。
"""

from __future__ import annotations

import sys
from typing import Dict, Optional

from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtGui import QBrush, QColor, QFont, QIcon, QKeySequence
from PyQt5.QtWidgets import (
    QAction,
    QApplication,
    QComboBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMainWindow,
    QProgressBar,
    QPushButton,
    QStatusBar,
    QTableWidget,
    QTableWidgetItem,
    QToolBar,
    QVBoxLayout,
    QWidget,
)

from gui.key_dialog import KeyManagerDialog
from gui.worker import QueryWorker
from providers.base import (
    STATUS_DISPLAY_MAP,
    BalanceResult,
    StatusCode,
)
from providers import ProviderFactory

# 状态码对应的行背景色
STATUS_BG_COLORS: Dict[StatusCode, QColor] = {
    StatusCode.SUCCESS: QColor("#e8f5e9"),  # 浅绿
    StatusCode.LIMITED: QColor("#fff8e1"),  # 浅黄
    StatusCode.NO_KEY: QColor("#f5f5f5"),  # 浅灰
    StatusCode.AUTH_FAILED: QColor("#ffebee"),  # 浅红
    StatusCode.TIMEOUT: QColor("#fff3e0"),  # 浅橙
    StatusCode.NETWORK_ERROR: QColor("#ffebee"),  # 浅红
}

# 状态码对应的文本色
STATUS_FG_COLORS: Dict[StatusCode, QColor] = {
    StatusCode.SUCCESS: QColor("#2e7d32"),
    StatusCode.LIMITED: QColor("#f57f17"),
    StatusCode.NO_KEY: QColor("#9e9e9e"),
    StatusCode.AUTH_FAILED: QColor("#c62828"),
    StatusCode.TIMEOUT: QColor("#e65100"),
    StatusCode.NETWORK_ERROR: QColor("#c62828"),
}

PROVIDER_NAMES = [p.name for p in ProviderFactory.get_all()]


def fmt_amount(val: Optional[float]) -> str:
    """格式化金额。"""
    if val is None:
        return "-"
    return f"${val:.2f}"


def fmt_used(result: BalanceResult) -> str:
    """格式化已用列。"""
    if result.status_code != StatusCode.SUCCESS:
        return result.error_msg or "-"
    if result.used is not None:
        return f"{result.used:.2f}"
    return "-"


def fmt_count(val: Optional[int]) -> str:
    """格式化模型数。"""
    if val is None:
        return "-"
    return str(val)


class MainWindow(QMainWindow):
    """主窗口：工具栏 + 结果表格 + 进度条 + 状态栏。"""

    def __init__(self):
        super().__init__()
        self._results: Dict[str, BalanceResult] = {}
        self._worker: Optional[QueryWorker] = None
        self._setup_ui()
        self._setup_shortcuts()

    def _setup_ui(self) -> None:
        """构建完整UI布局。"""
        self.setWindowTitle("AI 余额查询器 - 余额 & Token 聚合查询")
        self.resize(980, 520)
        self.setMinimumSize(780, 420)

        # 中心组件
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QVBoxLayout(central)
        main_layout.setSpacing(12)
        main_layout.setContentsMargins(16, 12, 16, 12)

        # === 工具栏 ===
        toolbar_layout = QHBoxLayout()

        key_btn = QPushButton("🔑 管理密钥")
        key_btn.clicked.connect(self._open_key_dialog)
        key_btn.setMinimumHeight(36)

        query_all_btn = QPushButton("🔄 全部查询")
        query_all_btn.clicked.connect(self._query_all)
        query_all_btn.setMinimumHeight(36)
        query_all_btn.setStyleSheet(
            "QPushButton { background-color: #1976D2; color: white; "
            "padding: 6px 16px; font-weight: bold; border-radius: 4px; }"
            "QPushButton:hover { background-color: #1565C0; }"
        )

        toolbar_layout.addWidget(key_btn)
        toolbar_layout.addWidget(query_all_btn)
        toolbar_layout.addSpacing(20)

        # 单平台查询
        single_label = QLabel("单独查询:")
        toolbar_layout.addWidget(single_label)

        self._provider_combo = QComboBox()
        self._provider_combo.addItems(PROVIDER_NAMES)
        self._provider_combo.setMinimumWidth(120)
        toolbar_layout.addWidget(self._provider_combo)

        single_query_btn = QPushButton("查询")
        single_query_btn.clicked.connect(self._query_single)
        single_query_btn.setMinimumHeight(32)
        toolbar_layout.addWidget(single_query_btn)

        toolbar_layout.addStretch()
        main_layout.addLayout(toolbar_layout)

        # === 表格 ===
        self._table = QTableWidget()
        self._table.setColumnCount(6)
        self._table.setHorizontalHeaderLabels(
            ["平台", "状态", "总额度", "可用余额", "已用 / 状态说明", "模型数"]
        )
        self._table.setRowCount(len(PROVIDER_NAMES))
        self._table.horizontalHeader().setSectionResizeMode(
            QHeaderView.Stretch
        )
        self._table.horizontalHeader().setSectionResizeMode(
            0, QHeaderView.ResizeToContents
        )
        self._table.horizontalHeader().setSectionResizeMode(
            5, QHeaderView.ResizeToContents
        )
        self._table.setEditTriggers(QTableWidget.NoEditTriggers)
        self._table.setSelectionBehavior(QTableWidget.SelectRows)
        self._table.setAlternatingRowColors(False)
        self._table.verticalHeader().setVisible(False)
        self._table.setMinimumHeight(200)
        self._table.setFont(QFont("Microsoft YaHei", 10))

        # 初始填充空行
        for i, name in enumerate(PROVIDER_NAMES):
            self._table.setItem(i, 0, QTableWidgetItem(name))
            for j in range(1, 6):
                item = QTableWidgetItem("-")
                item.setTextAlignment(Qt.AlignCenter)
                self._table.setItem(i, j, item)

        main_layout.addWidget(self._table, 1)

        # === 进度条 ===
        self._progress = QProgressBar()
        self._progress.setMaximum(0)  # 初始不活跃
        self._progress.setMaximum(100)
        self._progress.setValue(0)
        self._progress.setVisible(False)
        self._progress.setFixedHeight(18)
        main_layout.addWidget(self._progress)

        # === 状态栏 ===
        self._status_bar = QStatusBar()
        self.setStatusBar(self._status_bar)
        self._status_label = QLabel("就绪 - 点击「全部查询」或「管理密钥」开始")
        self._status_label.setStyleSheet("padding: 4px;")
        self._status_bar.addWidget(self._status_label, 1)

    def _setup_shortcuts(self) -> None:
        """设置键盘快捷键。"""
        quit_action = QAction("退出", self)
        quit_action.setShortcut(QKeySequence("Ctrl+Q"))
        quit_action.triggered.connect(self.close)
        self.addAction(quit_action)

        key_action = QAction("管理密钥", self)
        key_action.setShortcut(QKeySequence("Ctrl+K"))
        key_action.triggered.connect(self._open_key_dialog)
        self.addAction(key_action)

        refresh_action = QAction("全部查询", self)
        refresh_action.setShortcut(QKeySequence("F5"))
        refresh_action.triggered.connect(self._query_all)
        self.addAction(refresh_action)

    def _open_key_dialog(self) -> None:
        """打开密钥管理弹窗。"""
        dlg = KeyManagerDialog(self)
        dlg.exec_()

    def _query_all(self) -> None:
        """查询所有平台。"""
        self._start_query(None)

    def _query_single(self) -> None:
        """查询选中的单个平台。"""
        name = self._provider_combo.currentText()
        self._start_query([name])

    def _start_query(self, platform_names: list[str] | None) -> None:
        """启动后台查询。

        Args:
            platform_names: 平台名列表，None表示全部。
        """
        if self._worker and self._worker.isRunning():
            return  # 防止重复查询

        self._progress.setVisible(True)
        self._progress.setValue(0)
        self._status_label.setText("⏳ 查询中...")

        self._worker = QueryWorker(platform_names)
        self._worker.progress.connect(self._on_progress)
        self._worker.result_ready.connect(self._on_result)
        self._worker.all_done.connect(self._on_all_done)
        self._worker.start()

    def _on_progress(self, current: int, total: int, platform: str) -> None:
        """更新进度条。

        Args:
            current: 已完成数量。
            total: 总数量。
            platform: 刚完成的平台名。
        """
        pct = int(current / total * 100) if total > 0 else 0
        self._progress.setValue(pct)
        self._status_label.setText(f"⏳ 查询中... ({current}/{total}) 刚完成: {platform}")

    def _on_result(self, result: BalanceResult) -> None:
        """收到单个平台查询结果，更新表格对应行。

        Args:
            result: 余额查询结果。
        """
        self._results[result.provider] = result
        row = self._find_row(result.provider)
        if row < 0:
            return

        bg = STATUS_BG_COLORS.get(result.status_code, QColor("#ffffff"))
        fg = STATUS_FG_COLORS.get(result.status_code, QColor("#000000"))
        display = STATUS_DISPLAY_MAP.get(result.status_code, "未知")

        items = [
            QTableWidgetItem(result.provider),
            QTableWidgetItem(display),
            QTableWidgetItem(
                fmt_amount(result.total)
                if result.status_code == StatusCode.SUCCESS
                else "-"
            ),
            QTableWidgetItem(
                fmt_amount(result.available)
                if result.status_code == StatusCode.SUCCESS
                else "-"
            ),
            QTableWidgetItem(fmt_used(result)),
            QTableWidgetItem(fmt_count(result.model_count)),
        ]

        for col, item in enumerate(items):
            if col > 0:
                item.setTextAlignment(Qt.AlignCenter)
            item.setBackground(QBrush(bg))
            if col == 1:  # 状态列加粗着色
                item.setForeground(QBrush(fg))
                font = item.font()
                font.setBold(True)
                item.setFont(font)
            self._table.setItem(row, col, item)

    def _on_all_done(self, elapsed: float, total: int) -> None:
        """全部查询完成。

        Args:
            elapsed: 总耗时（秒）。
            total: 查询的平台总数。
        """
        self._progress.setValue(100)
        self._progress.setVisible(False)

        # 统计
        counts: Dict[StatusCode, int] = {}
        for r in self._results.values():
            counts[r.status_code] = counts.get(r.status_code, 0) + 1

        parts = []
        if StatusCode.SUCCESS in counts:
            parts.append(f"✅ {counts[StatusCode.SUCCESS]}正常")
        if StatusCode.LIMITED in counts:
            parts.append(f"⚠️ {counts[StatusCode.LIMITED]}受限")
        if StatusCode.NO_KEY in counts:
            parts.append(f"❌ {counts[StatusCode.NO_KEY]}无Key")
        if StatusCode.AUTH_FAILED in counts:
            parts.append(f"🔑 {counts[StatusCode.AUTH_FAILED]}鉴权失败")
        if StatusCode.TIMEOUT in counts:
            parts.append(f"⏱️ {counts[StatusCode.TIMEOUT]}超时")
        if StatusCode.NETWORK_ERROR in counts:
            parts.append(f"🌐 {counts[StatusCode.NETWORK_ERROR]}网络错误")

        summary = f"📊 总计: {total}个平台，{' | '.join(parts)}"
        timing = f"⏱️ 耗时: {elapsed:.2f}s"

        self._status_label.setText(f"{summary}    {timing}")

    def _find_row(self, provider_name: str) -> int:
        """根据平台名查找表格行号。

        Args:
            provider_name: 平台名称。

        Returns:
            行索引，未找到返回-1。
        """
        for i in range(self._table.rowCount()):
            item = self._table.item(i, 0)
            if item and item.text() == provider_name:
                return i
        return -1


def main() -> None:
    """应用入口。"""
    app = QApplication(sys.argv)
    app.setStyle("Fusion")

    # 全局字体
    font = QFont("Microsoft YaHei", 10)
    app.setFont(font)

    window = MainWindow()
    window.show()

    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
