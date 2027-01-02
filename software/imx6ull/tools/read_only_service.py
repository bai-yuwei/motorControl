#!/usr/bin/env python3
"""i.MX6ULL 本机只读网络服务。

服务只提供连接、版本、状态和试验包导出查询，拒绝所有控制命令。
默认绑定回环地址，避免在协议和认证确认前暴露到试验网络。
"""

from __future__ import print_function

import argparse
import binascii
import json
import logging
from logging.handlers import RotatingFileHandler
import os
import socketserver
import sys
import threading


MAX_REQUEST_BYTES = 4096
PROTOCOL_VERSION = 1
READ_ONLY_COMMANDS = frozenset(("VERSION", "STATUS", "EXPORT"))
CONTROL_COMMANDS = frozenset(("AUTHORIZE", "RUN_STEP", "WRITE_PWM", "STOP"))
KNOWN_COMMANDS = READ_ONLY_COMMANDS | CONTROL_COMMANDS | {"CONNECT"}


def event_handler(path: str, max_bytes: int = 1 << 20, backups: int = 3) -> RotatingFileHandler:
    """创建限额事件日志，默认单文件 1 MiB、3 份备份。"""
    if max_bytes < 1 or backups < 1:
        raise ValueError("日志容量与备份数必须为正")
    handler = RotatingFileHandler(path, maxBytes=max_bytes, backupCount=backups, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(message)s"))
    return handler


class ReadOnlyServiceState(object):
    """保存只读服务的客户端令牌和幂等响应。"""

    def __init__(self, host_version, handler=None):
        self.host_version = host_version
        self.clients = {}
        self._lock = threading.Lock()
        self._token_counter = 0
        self._events = None
        if handler is not None:
            self._events = logging.Logger("dc-servo-readonly", logging.INFO)
            self._events.addHandler(handler)

    def _new_token(self):
        self._token_counter += 1
        try:
            value = binascii.hexlify(os.urandom(16)).decode("ascii")
        except Exception:
            value = "%08x" % self._token_counter
        return "ro-" + value

    def _connect(self, request):
        client_id = request.get("client_id")
        if not isinstance(client_id, str) or not client_id or client_id in self.clients:
            return {"ok": False, "error": "CLIENT_ID_INVALID"}
        token = self._new_token()
        self.clients[client_id] = {"token": token, "last_request_id": None,
                                   "last_response": None}
        return {"ok": True, "token": token, "host_version": self.host_version,
                "protocol_version": PROTOCOL_VERSION,
                "service_mode": "read_only_standby"}

    def handle(self, request):
        """处理一个 JSON 对象并返回 JSON 对象。"""

        if not isinstance(request, dict):
            return {"ok": False, "error": "BAD_REQUEST"}
        command = request.get("command")
        if not isinstance(request.get("client_id", ""), str):
            return {"ok": False, "error": "BAD_REQUEST"}
        if command == "CONNECT":
            return self._connect(request)

        client_id = request.get("client_id")
        token = request.get("token")
        request_id = request.get("request_id")
        client = self.clients.get(client_id)
        if client is None or client.get("token") != token:
            return {"ok": False, "error": "AUTH_REQUIRED"}
        if not isinstance(command, str):
            return {"ok": False, "error": "BAD_REQUEST"}
        if not isinstance(request_id, str) or not request_id:
            return {"ok": False, "error": "BAD_REQUEST"}
        if request_id == client.get("last_request_id"):
            return dict(client["last_response"])

        if command == "VERSION":
            response = {"ok": True, "host_version": self.host_version,
                        "protocol_version": PROTOCOL_VERSION,
                        "service_mode": "read_only_standby"}
        elif command == "STATUS":
            response = {"ok": True, "state": "read_only_standby",
                        "controller": None, "serial_enabled": False}
        elif command == "EXPORT":
            response = {"ok": True, "state": "read_only_standby",
                        "format": "package"}
        elif command in CONTROL_COMMANDS:
            response = {"ok": False, "error": "READ_ONLY_SERVICE"}
        elif command in READ_ONLY_COMMANDS:
            response = {"ok": False, "error": "BAD_REQUEST"}
        else:
            response = {"ok": False, "error": "UNSUPPORTED"}
        client["last_request_id"] = request_id
        client["last_response"] = dict(response)
        return response

    def handle_line(self, line, owned=None):
        """解析一行 JSON 请求，拒绝超长、非法编码和非法 JSON。"""

        if len(line) > MAX_REQUEST_BYTES:
            return {"ok": False, "error": "REQUEST_TOO_LARGE"}
        try:
            request = json.loads(line.decode("utf-8"))
        except (UnicodeDecodeError, ValueError, TypeError):
            return {"ok": False, "error": "BAD_REQUEST"}
        with self._lock:
            response = self.handle(request)
            if owned is not None and response.get("ok") and "token" in response:
                owned[request["client_id"]] = response["token"]
        if self._events is not None:
            # 原始行、令牌、客户端名、请求编号和未识别命令均不写入事件日志。
            command = request.get("command") if isinstance(request, dict) else None
            if not isinstance(command, str) or command not in KNOWN_COMMANDS:
                command = "OTHER"
            self._events.info("%s %s", command, response.get("error", "OK"))
        return response

    def release(self, owned):
        """仅释放本连接成功建立且令牌仍匹配的会话。"""
        with self._lock:
            for client_id, token in owned.items():
                if self.clients.get(client_id, {}).get("token") == token:
                    del self.clients[client_id]


class ReadOnlyRequestHandler(socketserver.StreamRequestHandler):
    """处理一个 TCP 连接中的 JSON 行请求。"""

    def handle(self):
        owned = {}
        try:
            while True:
                line = self.rfile.readline(MAX_REQUEST_BYTES + 1)
                if not line:
                    return
                response = self.server.service.handle_line(line.rstrip(b"\r\n"), owned)
                payload = json.dumps(response, ensure_ascii=False, separators=(",", ":"))
                self.wfile.write((payload + "\n").encode("utf-8"))
                self.wfile.flush()
        finally:
            self.server.service.release(owned)


class ReadOnlyServer(socketserver.ThreadingTCPServer):
    """只读服务的线程 TCP 容器。"""

    allow_reuse_address = True
    daemon_threads = True

    def __init__(self, address, service):
        socketserver.ThreadingTCPServer.__init__(self, address, ReadOnlyRequestHandler)
        self.service = service


def serve(bind_address, port, host_version):
    """在指定地址启动只读服务，直到进程收到退出信号。"""

    path = os.environ.get("DC_SERVO_EVENT_LOG")
    handler = event_handler(path) if path else None
    try:
        service = ReadOnlyServiceState(host_version, handler)
        server = ReadOnlyServer((bind_address, port), service)
        try:
            server.serve_forever(poll_interval=0.5)
        finally:
            server.server_close()
    finally:
        if handler is not None:
            handler.close()


def main(argv=None):
    """解析命令行并启动服务。"""

    parser = argparse.ArgumentParser(description="i.MX6ULL 本机只读网络服务")
    parser.add_argument("--bind", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=19090)
    parser.add_argument("--version", default="0.1.0")
    args = parser.parse_args(argv)
    if args.port < 1 or args.port > 65535:
        parser.error("端口超出范围")
    try:
        serve(args.bind, args.port, args.version)
    except KeyboardInterrupt:
        return 0
    except Exception as exc:
        print("只读服务启动失败: %s" % exc, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
