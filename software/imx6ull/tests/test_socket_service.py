"""本地 socket JSON 行服务测试。"""

from __future__ import annotations

import importlib.util
import json
import socket
import sys
from pathlib import Path


ROOT = Path(__file__).parents[3]
TOOLS = ROOT / "software" / "imx6ull" / "tools"
sys.path.insert(0, str(TOOLS))


def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


service_state = load_module("service_state_for_socket", TOOLS / "service_state.py")
socket_service = load_module("socket_service", TOOLS / "socket_service.py")


def exchange(client: socket.socket, endpoint: socket_service.SocketServiceSession,
             request: dict, split_at: int | None = None) -> dict:
    payload = json.dumps(request).encode("utf-8") + b"\n"
    if split_at is None:
        client.sendall(payload)
        assert endpoint.serve_once() is True
    else:
        client.sendall(payload[:split_at])
        assert endpoint.serve_once() is True
        client.sendall(payload[split_at:])
        assert endpoint.serve_once() is True
    return json.loads(client.recv(4096).decode("utf-8"))


def test_split_json_line_and_replay() -> None:
    service = service_state.LocalControlService("0.1.0")
    token = service.connect("pc-1")
    client, server = socket.socketpair()
    endpoint = socket_service.SocketServiceSession(server, service)
    request = {"client_id": "pc-1", "token": token, "request_id": "v1", "command": "VERSION"}
    try:
        first = exchange(client, endpoint, request, split_at=5)
        second = exchange(client, endpoint, request)
        assert first == second
        assert first["host_version"] == "0.1.0"
    finally:
        endpoint.close()
        client.close()


def test_bad_request_and_remote_control_rejection() -> None:
    service = service_state.LocalControlService("0.1.0")
    token = service.connect("pc-1")
    client, server = socket.socketpair()
    endpoint = socket_service.SocketServiceSession(server, service)
    try:
        client.sendall(b"not-json\n")
        endpoint.serve_once()
        assert json.loads(client.recv(4096).decode())["error"] == "BAD_REQUEST"
        response = exchange(client, endpoint, {
            "client_id": "pc-1", "token": token, "request_id": "p1", "command": "WRITE_PWM"
        })
        assert response["error"] == "UNSUPPORTED_REMOTE_CONTROL"
    finally:
        endpoint.close()
        client.close()


def test_two_socket_clients_share_unique_control() -> None:
    service = service_state.LocalControlService("0.1.0")
    token1 = service.connect("pc-1")
    token2 = service.connect("pc-2")
    client1, server1 = socket.socketpair()
    client2, server2 = socket.socketpair()
    endpoint1 = socket_service.SocketServiceSession(server1, service)
    endpoint2 = socket_service.SocketServiceSession(server2, service)
    try:
        assert exchange(client1, endpoint1, {"client_id": "pc-1", "token": token1,
                                             "request_id": "a", "command": "AUTHORIZE",
                                             "local_permit": True})["ok"] is True
        response = exchange(client2, endpoint2, {"client_id": "pc-2", "token": token2,
                                                 "request_id": "b", "command": "AUTHORIZE",
                                                 "local_permit": True})
        assert response["error"] == "CONFLICT"
    finally:
        endpoint1.close()
        endpoint2.close()
        client1.close()
        client2.close()
