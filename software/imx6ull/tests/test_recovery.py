"""资源上限和异常恢复测试。"""

from __future__ import annotations

import importlib.util
from pathlib import Path


ROOT = Path(__file__).parents[3]
MODULE_PATH = ROOT / "software" / "imx6ull" / "tools" / "recovery.py"
SPEC = importlib.util.spec_from_file_location("recovery", MODULE_PATH)
assert SPEC is not None and SPEC.loader is not None
RECOVERY = importlib.util.module_from_spec(SPEC)
import sys

sys.modules[SPEC.name] = RECOVERY
SPEC.loader.exec_module(RECOVERY)


def test_resource_limits_and_unclean_recovery(tmp_path: Path) -> None:
    manager = RECOVERY.RecoveryManager(
        tmp_path / "state.json",
        RECOVERY.ResourceLimits(min_free_bytes=100, max_queue_depth=4, max_record_bytes=1000),
    )
    try:
        manager.start_run("run-1", free_bytes=99, queue_depth=1, record_bytes=10)
    except RECOVERY.RecoveryError:
        pass
    else:
        raise AssertionError("磁盘空间不足应拒绝试验")
    manager.start_run("run-1", free_bytes=100, queue_depth=4, record_bytes=1000)
    recovered = RECOVERY.RecoveryManager(manager.state_path, manager.limits).recover_after_restart()
    assert recovered["state"] == "read_only_standby"
    assert recovered["reason"] == "unclean_shutdown"


def test_complete_run_and_log_rotation(tmp_path: Path) -> None:
    state_path = tmp_path / "state.json"
    manager = RECOVERY.RecoveryManager(state_path, RECOVERY.ResourceLimits(min_free_bytes=0))
    manager.start_run("run-2", free_bytes=0, queue_depth=0, record_bytes=0)
    manager.complete_run("run-2")
    assert manager.recover_after_restart()["reason"] == "restart"
    for index in range(4):
        (tmp_path / f"session-{index}.log").write_text(str(index), encoding="utf-8")
    removed = RECOVERY.rotate_logs(tmp_path, "session-", 2)
    assert len(removed) == 2
    assert len(list(tmp_path.glob("session-*.log"))) == 2
