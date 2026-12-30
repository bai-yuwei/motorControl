"""隔离网络服务状态机测试。"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


ROOT = Path(__file__).parents[3]
MODULE_PATH = ROOT / "software" / "imx6ull" / "tools" / "service_state.py"
SPEC = importlib.util.spec_from_file_location("service_state", MODULE_PATH)
assert SPEC is not None and SPEC.loader is not None
SERVICE = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = SERVICE
SPEC.loader.exec_module(SERVICE)


def test_read_only_queries_and_replay_are_idempotent() -> None:
    service = SERVICE.LocalControlService("0.1.0")
    token = service.connect("pc-1")
    version = service.handle("pc-1", token, "r1", "VERSION")
    assert version["ok"] is True
    assert service.handle("pc-1", token, "r1", "VERSION") == version
    assert service.handle("pc-1", "wrong", "r2", "STATUS")["error"] == "AUTH_REQUIRED"


def test_unique_control_local_permit_and_remote_pwm_rejection() -> None:
    service = SERVICE.LocalControlService("0.1.0")
    token1 = service.connect("pc-1")
    token2 = service.connect("pc-2")
    assert service.handle("pc-1", token1, "a1", "AUTHORIZE")["error"] == "LOCAL_PERMIT_REQUIRED"
    assert service.handle("pc-1", token1, "a2", "AUTHORIZE", local_permit=True)["ok"] is True
    assert service.handle("pc-2", token2, "a3", "AUTHORIZE", local_permit=True)["error"] == "CONFLICT"
    assert service.handle("pc-1", token1, "p1", "WRITE_PWM")["error"] == "UNSUPPORTED_REMOTE_CONTROL"


def test_disconnect_and_lease_timeout_return_to_read_only() -> None:
    service = SERVICE.LocalControlService("0.1.0", lease_ms=100)
    token = service.connect("pc-1", now_ms=10)
    assert service.handle("pc-1", token, "a1", "AUTHORIZE", now_ms=10, local_permit=True)["ok"] is True
    service.tick(109)
    assert service.state == SERVICE.ServiceState.CONTROL_AUTHORIZED
    service.tick(110)
    assert service.state == SERVICE.ServiceState.READ_ONLY_STANDBY
    assert service.handle("pc-1", token, "s1", "STATUS")["error"] == "AUTH_REQUIRED"


def test_stop_is_available_and_clears_control() -> None:
    service = SERVICE.LocalControlService("0.1.0")
    token = service.connect("pc-1")
    service.handle("pc-1", token, "a1", "AUTHORIZE", local_permit=True)
    response = service.handle("pc-1", token, "stop", "STOP")
    assert response["ok"] is True
    assert service.controller_id is None
    assert service.state == SERVICE.ServiceState.READ_ONLY_STANDBY


def test_repeated_status_requests_keep_service_stable() -> None:
    service = SERVICE.LocalControlService("0.1.0")
    token = service.connect("pc-1")
    for index in range(1000):
        response = service.handle("pc-1", token, f"status-{index}", "STATUS", now_ms=index)
        assert response["ok"] is True
        assert response["state"] == SERVICE.ServiceState.READ_ONLY_STANDBY.value
