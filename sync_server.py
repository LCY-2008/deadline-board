#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Deadline 看板 · 本地同步服务

作用：
  1. 把当前目录当作静态站点提供（打开 http://localhost:8000 就是看板）
  2. 提供 /api/data 读写接口，数据保存在同目录的 data.json
  3. 同一 Wi-Fi 下的手机访问 http://<电脑局域网IP>:8000 即可共享同一份数据

只依赖 Python 标准库，不需要安装任何东西。
用法：
  python sync_server.py            # 默认 8000 端口
  python sync_server.py 8080       # 指定端口
  python sync_server.py --no-open  # 不自动打开浏览器
"""

import json
import os
import socket
import sys
import tempfile
import threading
import time
import urllib.request
import webbrowser
from concurrent.futures import ThreadPoolExecutor
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from urllib.parse import urlparse

BASE = os.path.dirname(os.path.abspath(__file__))
DATA_FILE = os.path.join(BASE, "data.json")
APP_ID = "deadline-board"
LOCK = threading.Lock()
STATE = {"rev": 0, "updatedAt": None, "data": None}


def load_state():
    if not os.path.exists(DATA_FILE):
        return
    try:
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            obj = json.load(f)
        if isinstance(obj, dict) and isinstance(obj.get("data"), dict):
            STATE["rev"] = int(obj.get("rev", 0))
            STATE["updatedAt"] = obj.get("updatedAt")
            STATE["data"] = obj.get("data")
    except Exception as exc:  # noqa: BLE001
        print(f"[warn] 读取 data.json 失败：{exc}")


def atomic_save():
    fd, tmp = tempfile.mkstemp(dir=BASE, prefix=".data-", suffix=".json")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(STATE, f, ensure_ascii=False, indent=2)
        os.replace(tmp, DATA_FILE)
    finally:
        if os.path.exists(tmp):
            try:
                os.remove(tmp)
            except OSError:
                pass


def lan_ip():
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.connect(("8.8.8.8", 80))
        return sock.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        sock.close()


def candidate_ips():
    ips = []
    primary = lan_ip()
    if primary and primary != "127.0.0.1":
        ips.append(primary)
    try:
        for ip in socket.gethostbyname_ex(socket.gethostname())[2]:
            if ip.startswith("127.") or ip.startswith("169.254.") or ip in ips:
                continue
            ips.append(ip)
    except OSError:
        pass
    return ips or ["127.0.0.1"]


def already_running(port):
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health", timeout=0.5) as resp:
            return json.loads(resp.read().decode("utf-8")).get("app") == APP_ID
    except Exception:  # noqa: BLE001
        return False


def find_running(start, count=10):
    ports = list(range(start, start + count))
    with ThreadPoolExecutor(max_workers=count) as pool:
        results = list(pool.map(already_running, ports))
    for candidate, running in zip(ports, results):
        if running:
            return candidate
    return None


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=BASE, **kwargs)

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def log_message(self, fmt, *args):
        # 只打印错误，避免轮询刷屏
        if args and str(args[0]).startswith(("4", "5")):
            super().log_message(fmt, *args)

    def _send_json(self, code, payload):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = urlparse(self.path).path
        if path == "/api/health":
            with LOCK:
                self._send_json(200, {"app": APP_ID, "rev": STATE["rev"]})
            return
        if path == "/api/data":
            with LOCK:
                if STATE["data"] is None:
                    self.send_response(204)
                    self.end_headers()
                    return
                payload = {
                    "rev": STATE["rev"],
                    "updatedAt": STATE["updatedAt"],
                    "data": STATE["data"],
                }
            self._send_json(200, payload)
            return
        super().do_GET()

    def do_PUT(self):
        path = urlparse(self.path).path
        if path != "/api/data":
            self.send_error(404)
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length)
            payload = json.loads(raw.decode("utf-8"))
            data = payload.get("data")
            if not isinstance(data, dict) or not isinstance(data.get("tasks"), list):
                raise ValueError("payload 缺少 data.tasks")
            with LOCK:
                STATE["rev"] += 1
                STATE["data"] = data
                STATE["updatedAt"] = time.strftime("%Y-%m-%dT%H:%M:%S")
                atomic_save()
                result = {"rev": STATE["rev"], "updatedAt": STATE["updatedAt"]}
            self._send_json(200, result)
        except Exception as exc:  # noqa: BLE001
            self._send_json(400, {"error": str(exc)})


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    port = int(args[0]) if args else 8000
    open_browser = "--no-open" not in sys.argv

    running = find_running(port)
    if running:
        print(f"服务已经在运行： http://localhost:{running}")
        print("直接打开这个地址即可，不需要重复启动。")
        sys.stdout.flush()
        if open_browser:
            webbrowser.open(f"http://localhost:{running}/")
        return 0

    load_state()
    server = None
    chosen = port
    for candidate in range(port, port + 10):
        try:
            server = ThreadingHTTPServer(("0.0.0.0", candidate), Handler)
            chosen = candidate
            break
        except OSError:
            continue
    if server is None:
        print(f"启动失败：端口 {port}-{port + 9} 都被占用")
        print("换一个端口试试：python sync_server.py 8080")
        return 1

    ips = candidate_ips()
    print("=" * 52)
    print("  Deadline 看板 · 本地同步服务已启动")
    print("=" * 52)
    print(f"  电脑打开：  http://localhost:{chosen}")
    print(f"  手机打开：  http://{ips[0]}:{chosen}")
    for extra in ips[1:]:
        print(f"     （备用）  http://{extra}:{chosen}")
    print(f"  数据文件：  {DATA_FILE}")
    print("  手机需和电脑连同一个 Wi-Fi；首次启动如弹出防火墙提示，请允许。")
    print("  关闭这个窗口即停止服务。")
    print("=" * 52)
    sys.stdout.flush()

    if open_browser:
        threading.Timer(0.8, lambda: webbrowser.open(f"http://localhost:{chosen}/")).start()

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n已停止。")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
