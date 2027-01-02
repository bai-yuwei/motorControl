"""只读网络服务测试。"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import socket
import subprocess
import sys
import time

import pytest


ROOT = Path(__file__).parents[3]
MODULE_PATH = ROOT / "software" / "imx6ull" / "tools" / "read_only_service.py"
SPEC = importlib.util.spec_from_file_location("read_only_service", MODULE_PATH)
assert SPEC is not None and SPEC.loader is not None
SERVICE = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = SERVICE
SPEC.loader.exec_module(SERVICE)


def test_read_only_commands_and_control_rejection() -> None:
    service = SERVICE.ReadOnlyServiceState("0.1.0")
    connected = service.handle({"command": "CONNECT", "client_id": "pc-1"})
    assert connected["ok"] is True
    token = connected["token"]
    base = {"client_id": "pc-1", "token": token}
    version = service.handle(dict(base, request_id="v1", command="VERSION"))
    assert version["service_mode"] == "read_only_standby"
    status = service.handle(dict(base, request_id="s1", command="STATUS"))
    assert status["serial_enabled"] is False
    denied = service.handle(dict(base, request_id="p1", command="WRITE_PWM"))
    assert denied["error"] == "READ_ONLY_SERVICE"


def test_replay_and_bad_authentication() -> None:
    service = SERVICE.ReadOnlyServiceState("0.1.0")
    token = service.handle({"command": "CONNECT", "client_id": "pc-1"})["token"]
    request = {"client_id": "pc-1", "token": token, "request_id": "v1", "command": "VERSION"}
    first = service.handle(request)
    assert service.handle(request) == first
    assert service.handle(dict(request, token="wrong", request_id="v2"))["error"] == "AUTH_REQUIRED"
    assert service.handle_line(b"not-json")["error"] == "BAD_REQUEST"
    assert service.handle_line(b"{}\n")["error"] == "AUTH_REQUIRED"


def test_line_limit_and_json_response() -> None:
    service = SERVICE.ReadOnlyServiceState("0.1.0")
    response = service.handle_line(b"x" * (SERVICE.MAX_REQUEST_BYTES + 1))
    assert response["error"] == "REQUEST_TOO_LARGE"
    encoded = json.dumps({"command": "CONNECT", "client_id": "pc-2"}).encode("utf-8")
    assert service.handle_line(encoded)["ok"] is True


def test_reconnect_releases_old_client_and_token() -> None:
    from readonly_soak import run_soak

    report = run_soak(0, per_connection=2)
    assert report["connections"] == 2
    assert report["queries"] == 4
    assert report["remaining_clients"] == 0


def test_failed_second_login_cannot_release_first_session() -> None:
    service = SERVICE.ReadOnlyServiceState("0.1.0")
    owner, other = {}, {}
    login = b'{"command":"CONNECT","client_id":"same"}'
    token = service.handle_line(login, owner)["token"]
    assert service.handle_line(login, other)["error"] == "CLIENT_ID_INVALID"
    service.release(other)
    request = {"command": "STATUS", "client_id": "same", "token": token, "request_id": "1"}
    assert service.handle(request)["ok"] is True
    service.release(owner)
    assert service.handle(request)["error"] == "AUTH_REQUIRED"


def test_event_log_rotates_and_does_not_expose_credentials(tmp_path: Path) -> None:
    """小限额强制轮换，核对备份上限、最新事件和敏感字段。"""
    path = tmp_path / "service.log"
    for run in range(2):
        handler = SERVICE.event_handler(str(path), max_bytes=256, backups=2)
        try:
            service = SERVICE.ReadOnlyServiceState("test", handler)
            token = service.handle_line(b'{"command":"CONNECT","client_id":"private-id"}')["token"]
            for index in range(30):
                request = {"command": "STATUS", "client_id": "private-id",
                           "token": token, "request_id": "private-{}".format(index)}
                assert service.handle_line(json.dumps(request).encode())["ok"]
            service.handle_line(b'{"command":"private-command"}')
        finally:
            handler.close()
        paths = sorted(tmp_path.glob("service.log*"))
        assert len(paths) == 3
        for item in paths:
            data = item.read_bytes()
            assert 0 < len(data) <= 256
            assert token.encode() not in data and b"private" not in data
        assert "STATUS" in path.read_text(encoding="utf-8") or "STATUS" in paths[1].read_text()
        assert "AUTH_REQUIRED" in path.read_text(encoding="utf-8")


def test_abrupt_service_exit_requires_fresh_connection(tmp_path: Path) -> None:
    """中断测试专用回环服务，重建进程后旧令牌不得继续使用。"""
    from readonly_soak import exchange

    child = """
import os, sys, threading
from pathlib import Path
from read_only_service import ReadOnlyServer, ReadOnlyServiceState, event_handler
folder = Path(sys.argv[1])
handler = event_handler(str(folder / 'events.log'))
server = ReadOnlyServer(('127.0.0.1', 0), ReadOnlyServiceState('test', handler))
threading.Thread(target=server.serve_forever, daemon=True).start()
ready = folder / 'port.tmp'
ready.write_text(str(server.server_address[1]), encoding='ascii')
ready.replace(folder / 'port')
if sys.stdin.readline().strip() == 'crash':
    os._exit(73)
server.shutdown()
server.server_close()
handler.close()
"""
    previous = None
    ready = tmp_path / "port"
    for index in range(2):
        ready.unlink(missing_ok=True)
        process = subprocess.Popen([sys.executable, "-B", "-c", child, str(tmp_path)],
                                   cwd=MODULE_PATH.parent, stdin=subprocess.PIPE)
        try:
            deadline = time.monotonic() + 5
            while not ready.exists():
                if process.poll() is not None or time.monotonic() > deadline:
                    pytest.fail("测试服务未就绪")
                time.sleep(0.02)
            address = ("127.0.0.1", int(ready.read_text(encoding="ascii")))
            with socket.create_connection(address, timeout=3) as sock, sock.makefile("rwb") as stream:
                base = {"client_id": "offline", "command": "STATUS", "request_id": "1"}
                if previous is not None:
                    assert exchange(stream, dict(base, token=previous))["error"] == "AUTH_REQUIRED"
                token = exchange(stream, {"command": "CONNECT", "client_id": "offline"})["token"]
                assert token != previous
                reply = exchange(stream, dict(base, token=token))
                assert reply == {"ok": True, "controller": None, "serial_enabled": False,
                                 "state": "read_only_standby"}
                previous = token
                process.communicate(b"crash\n" if index == 0 else b"exit\n", timeout=5)
                assert process.returncode == (73 if index == 0 else 0)
        finally:
            if process.poll() is None:
                process.kill()
                process.wait(timeout=5)
    assert (tmp_path / "events.log").read_text().count("STATUS OK") == 2
