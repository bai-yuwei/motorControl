"""只读网络服务测试。"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import sys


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
