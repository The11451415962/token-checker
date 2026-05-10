"""KeyManagerDialog - API密钥管理弹窗。

提供标签页式的密钥管理界面，支持添加、修改、删除、测试各平台Key。
"""

from __future__ import annotations

from typing import Dict, Optional

from PyQt5.QtCore import Qt, QThread, pyqtSignal
from PyQt5.QtWidgets import (
    QCheckBox,
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from gui.key_store import PLATFORM_LABELS, PLATFORM_KEYS, key_store


class _TestWorker(QThread):
    """后台测试单个平台Key有效性的Worker。"""

    result_ready = pyqtSignal(str, bool, str)

    def __init__(self, platform_key: str, api_key: str, parent=None):
        super().__init__(parent)
        self._platform_key = platform_key
        self._api_key = api_key

    def run(self) -> None:
        """测试Key有效性。"""
        import requests

        test_endpoints = {
            "deepseek": (
                "https://api.deepseek.com/user/balance",
                {"Authorization": f"Bearer {self._api_key}"},
            ),
            "moonshot": (
                "https://api.moonshot.cn/v1/users/me/balance",
                {"Authorization": f"Bearer {self._api_key}"},
            ),
            "openai": (
                "https://api.openai.com/v1/models",
                {"Authorization": f"Bearer {self._api_key}"},
            ),
            "dashscope": (
                "https://dashscope.aliyuncs.com/compatible-mode/v1/models",
                {"Authorization": f"Bearer {self._api_key}"},
            ),
            "gemini": (
                "https://generativelanguage.googleapis.com/v1beta/models",
                {"x-goog-api-key": self._api_key},
            ),
        }

        endpoint = test_endpoints.get(self._platform_key)
        if endpoint is None:
            self.result_ready.emit(self._platform_key, True, "无需在线验证")
            return

        url, headers = endpoint
        try:
            resp = requests.get(url, headers=headers, timeout=10)
            if resp.status_code in (200, 201):
                self.result_ready.emit(self._platform_key, True, "连接成功 ✓")
            elif resp.status_code == 401:
                self.result_ready.emit(self._platform_key, False, "Key无效 (401)")
            elif resp.status_code == 403:
                self.result_ready.emit(self._platform_key, False, "无权限 (403)")
            else:
                self.result_ready.emit(
                    self._platform_key, False, f"异常响应 ({resp.status_code})"
                )
        except requests.Timeout:
            self.result_ready.emit(self._platform_key, False, "连接超时")
        except requests.ConnectionError:
            self.result_ready.emit(self._platform_key, False, "网络错误")
        except Exception as e:
            self.result_ready.emit(self._platform_key, False, str(e)[:50])


class KeyManagerDialog(QDialog):
    """API密钥管理弹窗。

    提供标签页式界面，每个平台一个标签页，
    支持编辑、测试、保存、删除操作。
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self._inputs: Dict[str, QLineEdit] = {}
        self._status_labels: Dict[str, QLabel] = {}
        self._test_workers: list[_TestWorker] = []
        self._setup_ui()
        self._load_keys()
        self.setWindowTitle("🔑 API 密钥管理")
        self.resize(520, 380)

    def _setup_ui(self) -> None:
        """构建UI布局。"""
        layout = QVBoxLayout(self)

        # 标签页
        self._tabs = QTabWidget()
        layout.addWidget(self._tabs)

        # 单密钥平台
        single_key_platforms = ["deepseek", "moonshot", "openai", "dashscope", "gemini"]
        for pk in single_key_platforms:
            tab = self._create_key_tab(pk)
            self._tabs.addTab(tab, PLATFORM_LABELS.get(pk, pk))

        # 火山引擎（双密钥）
        volc_tab = self._create_volcengine_tab()
        self._tabs.addTab(volc_tab, "火山引擎 (豆包)")

        # 底栏按钮
        btn_layout = QHBoxLayout()

        self._save_all_btn = QPushButton("💾 全部保存")
        self._save_all_btn.clicked.connect(self._save_all)
        self._save_all_btn.setStyleSheet(
            "QPushButton { background-color: #4CAF50; color: white; "
            "padding: 8px 16px; font-weight: bold; border-radius: 4px; }"
            "QPushButton:hover { background-color: #45a049; }"
        )

        close_btn = QPushButton("关闭")
        close_btn.clicked.connect(self.close)

        btn_layout.addWidget(self._save_all_btn)
        btn_layout.addStretch()
        btn_layout.addWidget(close_btn)
        layout.addLayout(btn_layout)

    def _create_key_tab(self, platform_key: str) -> QWidget:
        """创建单密钥平台的标签页。

        Args:
            platform_key: 平台键名。

        Returns:
            QWidget: 标签页组件。
        """
        widget = QWidget()
        layout = QVBoxLayout(widget)

        form = QFormLayout()
        form.setSpacing(12)

        label = QLabel(
            f"请输入 {PLATFORM_LABELS.get(platform_key, platform_key)} 的 API Key:"
        )
        label.setWordWrap(True)
        layout.addWidget(label)

        input_row = QHBoxLayout()
        key_input = QLineEdit()
        key_input.setEchoMode(QLineEdit.Password)
        key_input.setPlaceholderText("sk-...")
        input_row.addWidget(key_input)

        show_cb = QCheckBox("显示")
        show_cb.toggled.connect(
            lambda checked, inp=key_input: (
                inp.setEchoMode(QLineEdit.Normal if checked else QLineEdit.Password)
            )
        )
        input_row.addWidget(show_cb)
        form.addRow("API Key:", input_row)

        layout.addLayout(form)

        # 测试连接
        test_row = QHBoxLayout()
        test_btn = QPushButton("🔍 测试连接")
        status_label = QLabel("")
        test_row.addWidget(test_btn)
        test_row.addWidget(status_label, 1)

        test_btn.clicked.connect(
            lambda checked, pk=platform_key, inp=key_input, sl=status_label: (
                self._test_connection(pk, inp.text().strip(), sl)
            )
        )

        layout.addLayout(test_row)

        # 删除
        del_btn = QPushButton("🗑 删除此密钥")
        del_btn.setStyleSheet("QPushButton { color: #d32f2f; }")
        del_btn.clicked.connect(
            lambda checked, pk=platform_key, inp=key_input: self._delete_key(
                pk, inp
            )
        )
        layout.addWidget(del_btn)

        layout.addStretch()
        self._inputs[platform_key] = key_input
        self._status_labels[platform_key] = status_label
        return widget

    def _create_volcengine_tab(self) -> QWidget:
        """创建火山引擎双密钥标签页。"""
        widget = QWidget()
        layout = QVBoxLayout(widget)

        label = QLabel("火山引擎使用 AK/SK 鉴权，请填写两项:")
        label.setWordWrap(True)
        layout.addWidget(label)

        form = QFormLayout()
        form.setSpacing(12)

        # AK
        ak_row = QHBoxLayout()
        ak_input = QLineEdit()
        ak_input.setPlaceholderText("Access Key")
        ak_row.addWidget(ak_input)
        show_ak = QCheckBox("显示")
        show_ak.toggled.connect(
            lambda checked: ak_input.setEchoMode(
                QLineEdit.Normal if checked else QLineEdit.Password
            )
        )
        ak_row.addWidget(show_ak)
        form.addRow("AK:", ak_row)

        # SK
        sk_row = QHBoxLayout()
        sk_input = QLineEdit()
        sk_input.setEchoMode(QLineEdit.Password)
        sk_input.setPlaceholderText("Secret Key")
        sk_row.addWidget(sk_input)
        show_sk = QCheckBox("显示")
        show_sk.toggled.connect(
            lambda checked: sk_input.setEchoMode(
                QLineEdit.Normal if checked else QLineEdit.Password
            )
        )
        sk_row.addWidget(show_sk)
        form.addRow("SK:", sk_row)

        layout.addLayout(form)

        # 删除
        del_btn = QPushButton("🗑 删除AK/SK")
        del_btn.setStyleSheet("QPushButton { color: #d32f2f; }")
        del_btn.clicked.connect(
            lambda: (
                ak_input.clear(),
                sk_input.clear(),
            )
        )
        layout.addWidget(del_btn)
        layout.addStretch()

        self._inputs["volcengine_ak"] = ak_input
        self._inputs["volcengine_sk"] = sk_input
        return widget

    def _load_keys(self) -> None:
        """从KeyStore加载已保存的Key到输入框。"""
        for pk in PLATFORM_KEYS:
            if pk in self._inputs:
                val = key_store.get(pk)
                if val:
                    self._inputs[pk].setText(val)

    def _save_all(self) -> None:
        """保存所有平台的Key到KeyStore。"""
        for pk, inp in self._inputs.items():
            text = inp.text().strip()
            if text:
                key_store.set(pk, text)
            else:
                key_store.delete(pk)
        QMessageBox.information(self, "保存成功", "所有 API Key 已保存！")

    def _delete_key(self, platform_key: str, inp: QLineEdit) -> None:
        """删除指定平台的Key。

        Args:
            platform_key: 平台键名。
            inp: 对应的输入框。
        """
        reply = QMessageBox.question(
            self,
            "确认删除",
            f"确定要删除 {PLATFORM_LABELS.get(platform_key, platform_key)} 的 Key 吗？",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if reply == QMessageBox.Yes:
            inp.clear()
            key_store.delete(platform_key)
            if platform_key in self._status_labels:
                self._status_labels[platform_key].setText("")

    def _test_connection(
        self, platform_key: str, api_key: str, status_label: QLabel
    ) -> None:
        """测试平台Key的有效性。

        Args:
            platform_key: 平台键名。
            api_key: 要测试的API Key。
            status_label: 显示结果的QLabel。
        """
        if not api_key:
            status_label.setText("⚠️ 请先输入 Key")
            status_label.setStyleSheet("color: orange;")
            return

        status_label.setText("⏳ 测试中...")
        status_label.setStyleSheet("color: gray;")

        worker = _TestWorker(platform_key, api_key)
        worker.result_ready.connect(self._on_test_result)
        worker.finished.connect(lambda w=worker: self._test_workers.remove(w))
        self._test_workers.append(worker)
        worker.start()

    def _on_test_result(self, pk: str, success: bool, msg: str) -> None:
        """处理测试结果回调。"""
        if pk in self._status_labels:
            label = self._status_labels[pk]
            label.setText(msg)
            label.setStyleSheet(
                f"color: {'green' if success else 'red'}; font-weight: bold;"
            )

    def closeEvent(self, event) -> None:
        """关闭弹窗时等待测试线程结束。"""
        for w in self._test_workers:
            if w.isRunning():
                w.wait(2000)
        super().closeEvent(event)
