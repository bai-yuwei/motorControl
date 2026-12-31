#!/usr/bin/env python3
"""i.MX6ULL 本机只读网络服务。

服务只提供连接、版本、状态和试验包导出查询，拒绝所有控制命令。
默认绑定回环地址，避免在协议和认证确认前暴露到试验网络。
"""

from __future__ import print_function

import argparse
import binascii
import json
import os
import socketserver
import sys


MAX_REQUEST_BYTES = 4096
PROTOCOL_VERSION = 1
READ_ONLY_COMMANDS = frozenset(("VERSION", "STATUS", "EXPORT"))
CONTROL_COMMANDS = frozenset(("AUTHORIZE", "RUN_STEP", "WRITE_PWM", "STOP"))


class ReadOnlyServiceState(object):
    """保存只读服务的客户端令牌和幂等响应。"""

    def __init__(self, host_version):
        self.host_version = host_version
        self.clients = {}
        self._token_counter = 0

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
        if command == "CONNECT":
            return self._connect(request)

        client_id = request.get("client_id")
        token = request.get("token")
        request_id = request.get("request_id")
        client = self.clients.get(client_id)
        if client is None or client.get("token") != token:
            return {"ok": False, "error": "AUTH_REQUIRED"}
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

    def handle_line(self, line):
        """解析一行 JSON 请求，拒绝超长、非法编码和非法 JSON。"""

        if len(line) > MAX_REQUEST_BYTES:
            return {"ok": False, "error": "REQUEST_TOO_LARGE"}
        try:
            request = json.loads(line.decode("utf-8"))
        except (UnicodeDecodeError, ValueError, TypeError):
            return {"ok": False, "error": "BAD_REQUEST"}
        return self.handle(request)


class ReadOnlyRequestHandler(socketserver.StreamRequestHandler):
    """处理一个 TCP 连接中的 JSON 行请求。"""

    def handle(self):
        while True:
            line = self.rfile.readline(MAX_REQUEST_BYTES + 1)
            if not line:
                return
            response = self.server.service.handle_line(line.rstrip(b"\r\n"))
            payload = json.dumps(response, ensure_ascii=False, separators=(",", ":"))
            self.wfile.write((payload + "\n").encode("utf-8"))
            self.wfile.flush()


class ReadOnlyServer(socketserver.ThreadingTCPServer):
    """只读服务的线程 TCP 容器。"""

    allow_reuse_address = True
    daemon_threads = True

    def __init__(self, address, service):
        socketserver.ThreadingTCPServer.__init__(self, address, ReadOnlyRequestHandler)
        self.service = service


def serve(bind_address, port, host_version):
    """在指定地址启动只读服务，直到进程收到退出信号。"""

    service = ReadOnlyServiceState(host_version)
    server = ReadOnlyServer((bind_address, port), service)
    try:
        server.serve_forever(poll_interval=0.5)
    finally:
        server.server_close()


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
