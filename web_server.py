#!/usr/bin/env python3
"""AI余额查询器 Web Server - 为dashboard.html提供HTTP API。

启动后访问 http://localhost:8899 即可使用Web仪表盘。
后端复用现有Provider体系，前端通过JSON API获取实时数据。

API 路由:
  GET  /api/keys          → 获取已保存的密钥列表（脱敏）
  POST /api/keys          → 保存密钥到KeyStore
  GET  /api/query/all     → 并发查询所有平台余额
  GET  /api/query/<name>  → 查询单个平台余额
  GET  /api/platforms     → 列出支持的平台
"""

from __future__ import annotations

import json
import os
import sys
from http.server import HTTPServer, SimpleHTTPRequestHandler
from typing import Any, Dict

# Ensure project root on path
PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, PROJECT_ROOT)

from providers.base import BalanceResult, StatusCode
from providers import ProviderFactory
from config import reload_config


class APIHandler(SimpleHTTPRequestHandler):
    """处理静态文件 + JSON API请求。"""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=os.path.join(PROJECT_ROOT, "gui"), **kwargs)

    # ── CORS preflight ──────────────────────────────────────────
    def do_OPTIONS(self):
        self.send_response(200)
        self._cors_headers()
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Access-Control-Max-Age", "86400")
        self.end_headers()

    def _cors_headers(self):
        self.send_header("Access-Control-Allow-Origin", "*")

    # ── GET ─────────────────────────────────────────────────────
    def do_GET(self):
        parsed = self._parse_path()
        path = parsed.path.rstrip("/") or "/"

        if path == "/api/keys":
            self._handle_get_keys()
        elif path == "/api/query/all":
            self._handle_query_all()
        elif path == "/api/platforms":
            self._handle_list_platforms()
        elif path.startswith("/api/query/"):
            platform = path.rsplit("/", 1)[-1]
            self._handle_query_single(platform)
        else:
            super().do_GET()

    # ── POST ────────────────────────────────────────────────────
    def do_POST(self):
        parsed = self._parse_path()
        path = parsed.path.rstrip("/") or "/"

        if path == "/api/keys":
            self._handle_save_keys()
        else:
            self._send_json({"error": "Not found"}, 404)

    def _parse_path(self):
        from urllib.parse import urlparse
        return urlparse(self.path)

    def _read_body(self) -> bytes:
        length = int(self.headers.get("Content-Length", 0))
        return self.rfile.read(length) if length > 0 else b""

    # ── API handlers ────────────────────────────────────────────

    def _handle_get_keys(self):
        """返回已保存的密钥列表（脱敏，仅显示后4位）。"""
        from gui.key_store import key_store
        all_keys = key_store.get_all()
        masked = {}
        for k, v in all_keys.items():
            if v:
                masked[k] = "••••" + v[-4:] if len(v) > 4 else "••••"
            else:
                masked[k] = None
        self._send_json({"keys": masked})

    def _handle_list_platforms(self):
        providers = ProviderFactory.get_all()
        platforms = [{"id": p.name.lower(), "name": p.name} for p in providers]
        self._send_json({"platforms": platforms})

    def _handle_query_all(self):
        reload_config(use_key_store=True)
        from main import query_all
        results, elapsed = query_all()
        self._send_json({
            "elapsed": round(elapsed, 2),
            "results": [_result_to_dict(r) for r in results],
        })

    def _handle_query_single(self, platform_name: str):
        reload_config(use_key_store=True)
        providers = ProviderFactory.get_all()
        target = next(
            (p for p in providers if p.name.lower() == platform_name.lower()), None
        )
        if not target:
            self._send_json({"error": f"Unknown platform: {platform_name}"}, 404)
            return

        result = target.get_balance()
        self._send_json({"result": _result_to_dict(result)})

    def _handle_save_keys(self):
        """接收前端POST的密钥JSON，保存到KeyStore。"""
        body = self._read_body()
        if not body:
            self._send_json({"error": "Empty body"}, 400)
            return

        try:
            keys = json.loads(body)
        except json.JSONDecodeError:
            self._send_json({"error": "Invalid JSON"}, 400)
            return

        from gui.key_store import key_store
        count = 0
        for k, v in keys.items():
            if v and isinstance(v, str) and v.strip():
                key_store.set(k, v.strip())
                count += 1

        print(f"  [Saved] {count} keys to {key_store._filepath}")
        self._send_json({"ok": True, "saved": count})

    # ── HTTP helpers ────────────────────────────────────────────

    def _send_json(self, data: Dict[str, Any], status: int = 200):
        body = json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self._cors_headers()
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format, *args):
        msg = args[0] if args else ""
        if "/api/" in str(msg):
            print(f"  API → {msg}")
        # Suppress static file logs


def _result_to_dict(r: BalanceResult) -> Dict[str, Any]:
    return {
        "provider": r.provider,
        "status_code": r.status_code.value,
        "status_text": r.status_text,
        "total": r.total,
        "available": r.available,
        "used": r.used,
        "unit": r.unit,
        "model_count": r.model_count,
        "error_msg": r.error_msg,
    }


def main():
    port = int(os.environ.get("PORT", 8899))
    server = HTTPServer(("0.0.0.0", port), APIHandler)
    print(f"\n  [AI Balance Dashboard]")
    print(f"  Open: http://localhost:{port}")
    print(f"  API:  http://localhost:{port}/api/query/all\n")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n  关闭服务器...")
        server.shutdown()


if __name__ == "__main__":
    main()
