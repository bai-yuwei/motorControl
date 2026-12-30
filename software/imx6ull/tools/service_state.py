"""隔离网络服务的离线状态机原型。"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class ServiceError(RuntimeError):
    """服务请求被拒绝。"""


class ServiceState(Enum):
    READ_ONLY_STANDBY = "read_only_standby"
    CONTROL_AUTHORIZED = "control_authorized"


@dataclass
class ClientSession:
    """一个远程客户端的最小会话记录。"""

    client_id: str
    token: str
    last_request_id: str | None = None
    last_response: dict[str, Any] | None = None
    last_activity_ms: int = 0


@dataclass
class LocalControlService:
    """只读优先的服务状态机，不生成逐拍控制输出。"""

    host_version: str
    protocol_version: int = 1
    lease_ms: int = 250
    state: ServiceState = ServiceState.READ_ONLY_STANDBY
    clients: dict[str, ClientSession] = field(default_factory=dict)
    controller_id: str | None = None
    _token_counter: int = 0

    def connect(self, client_id: str, now_ms: int = 0) -> str:
        """建立客户端会话并返回认证令牌。"""

        if not client_id or client_id in self.clients:
            raise ServiceError("客户端标识无效或已连接")
        self._token_counter += 1
        token = f"session-{self._token_counter:08d}"
        self.clients[client_id] = ClientSession(client_id, token, last_activity_ms=now_ms)
        return token

    def disconnect(self, client_id: str) -> None:
        """断开客户端并撤销它持有的控制权。"""

        self.clients.pop(client_id, None)
        if self.controller_id == client_id:
            self.controller_id = None
            self.state = ServiceState.READ_ONLY_STANDBY

    def tick(self, now_ms: int) -> None:
        """撤销超过租期的控制会话。"""

        if self.controller_id is None:
            return
        client = self.clients.get(self.controller_id)
        if client is None or now_ms - client.last_activity_ms >= self.lease_ms:
            self.disconnect(self.controller_id)

    def handle(self, client_id: str, token: str, request_id: str, command: str,
               now_ms: int = 0, local_permit: bool = False) -> dict[str, Any]:
        """处理一个幂等服务请求。"""

        client = self.clients.get(client_id)
        if client is None or client.token != token:
            return {"ok": False, "error": "AUTH_REQUIRED"}
        self.tick(now_ms)
        client = self.clients.get(client_id)
        if client is None:
            return {"ok": False, "error": "LEASE_EXPIRED"}
        if request_id == client.last_request_id and client.last_response is not None:
            return dict(client.last_response)
        if not request_id:
            return {"ok": False, "error": "BAD_REQUEST"}
        if command == "VERSION":
            response = {"ok": True, "host_version": self.host_version,
                        "protocol_version": self.protocol_version}
        elif command == "STATUS":
            response = {"ok": True, "state": self.state.value,
                        "controller": self.controller_id}
        elif command == "STOP":
            self.controller_id = None
            self.state = ServiceState.READ_ONLY_STANDBY
            response = {"ok": True, "state": self.state.value}
        elif command == "AUTHORIZE":
            if not local_permit:
                response = {"ok": False, "error": "LOCAL_PERMIT_REQUIRED"}
            elif self.controller_id not in (None, client_id):
                response = {"ok": False, "error": "CONFLICT"}
            else:
                self.controller_id = client_id
                self.state = ServiceState.CONTROL_AUTHORIZED
                response = {"ok": True, "state": self.state.value}
        elif command in {"RUN_STEP", "WRITE_PWM"}:
            response = {"ok": False, "error": "UNSUPPORTED_REMOTE_CONTROL"}
        elif command == "EXPORT":
            response = {"ok": True, "state": self.state.value, "format": "package"}
        else:
            response = {"ok": False, "error": "UNSUPPORTED"}
        client.last_request_id = request_id
        client.last_response = dict(response)
        client.last_activity_ms = now_ms
        return response
