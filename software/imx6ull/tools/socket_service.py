"""本地 JSON 行 socket 服务适配层。"""

from __future__ import annotations

import json
import socket
from typing import Any

from service_state import LocalControlService


MAX_REQUEST_BYTES = 4096


class SocketServiceSession:
    """把 JSON 行请求转换为离线服务状态机调用。"""

    def __init__(self, connection: socket.socket, service: LocalControlService) -> None:
        self.connection = connection
        self.service = service
        self.buffer = bytearray()
        self.closed = False

    def close(self) -> None:
        """关闭连接。"""

        if not self.closed:
            self.closed = True
            self.connection.close()

    def serve_once(self) -> bool:
        """读取并处理当前可用数据，返回连接是否仍可使用。"""

        if self.closed:
            return False
        try:
            chunk = self.connection.recv(4096)
        except OSError:
            self.close()
            return False
        if not chunk:
            self.close()
            return False
        self.buffer.extend(chunk)
        if len(self.buffer) > MAX_REQUEST_BYTES and b"\n" not in self.buffer:
            self._send({"ok": False, "error": "REQUEST_TOO_LARGE"})
            self.close()
            return False
        while b"\n" in self.buffer:
            line, _, remainder = self.buffer.partition(b"\n")
            self.buffer = bytearray(remainder)
            if len(line) > MAX_REQUEST_BYTES:
                self._send({"ok": False, "error": "REQUEST_TOO_LARGE"})
                self.close()
                return False
            self._handle_line(line)
        return True

    def _handle_line(self, line: bytes) -> None:
        try:
            request = json.loads(line.decode("utf-8"))
            if not isinstance(request, dict):
                raise ValueError("request must be an object")
            required = ("client_id", "token", "request_id", "command")
            if any(key not in request for key in required):
                raise ValueError("missing request field")
            response = self.service.handle(
                str(request["client_id"]),
                str(request["token"]),
                str(request["request_id"]),
                str(request["command"]),
                int(request.get("now_ms", 0)),
                bool(request.get("local_permit", False)),
            )
        except (UnicodeDecodeError, json.JSONDecodeError, TypeError, ValueError):
            response = {"ok": False, "error": "BAD_REQUEST"}
        self._send(response)

    def _send(self, response: dict[str, Any]) -> None:
        try:
            self.connection.sendall(json.dumps(response, ensure_ascii=False).encode("utf-8") + b"\n")
        except OSError:
            self.close()
