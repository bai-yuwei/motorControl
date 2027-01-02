"""资源上限和异常恢复测试。"""

from __future__ import annotations

import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest


ROOT = Path(__file__).parents[3]
MODULE_PATH = ROOT / "software" / "imx6ull" / "tools" / "recovery.py"
SPEC = importlib.util.spec_from_file_location("recovery", MODULE_PATH)
assert SPEC is not None and SPEC.loader is not None
RECOVERY = importlib.util.module_from_spec(SPEC)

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
    with pytest.raises(RECOVERY.RecoveryError):
        manager.start_run("run-1", free_bytes=100, queue_depth=4, record_bytes=1000)
    manager.start_run("run-1", free_bytes=1000, queue_depth=4, record_bytes=1000)
    recovered = RECOVERY.RecoveryManager(manager.state_path, manager.limits).recover_after_restart()
    assert recovered["state"] == "read_only_standby"
    assert recovered["reason"] == "unclean_shutdown"
    manager.start_run("run-2", free_bytes=100, queue_depth=4, record_bytes=100)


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


def test_recovery_is_visible_to_a_new_python_process(tmp_path: Path) -> None:
    state_path = tmp_path / "state.json"
    manager = RECOVERY.RecoveryManager(state_path, RECOVERY.ResourceLimits(min_free_bytes=0))
    manager.start_run("cross-process", free_bytes=0, queue_depth=0, record_bytes=0)
    code = (
        "import json, sys\n"
        f"sys.path.insert(0, {str(MODULE_PATH.parent)!r})\n"
        "from recovery import RecoveryManager\n"
        "result = RecoveryManager(__import__('pathlib').Path(sys.argv[1])).recover_after_restart()\n"
        "print(json.dumps(result))\n"
    )
    completed = subprocess.run([sys.executable, "-c", code, str(state_path)],
                               capture_output=True, text=True, check=True)
    result = json.loads(completed.stdout)
    assert result["reason"] == "unclean_shutdown"
    assert result["previous_run_id"] == "cross-process"


def test_process_dies_before_complete_replace(tmp_path: Path) -> None:
    """仅终止专用子进程，验证尾状态替换前崩溃不会误报完成。"""
    state_path = tmp_path / "run.json"
    code = """
from pathlib import Path
import os, sys
from recovery import RecoveryManager
manager = RecoveryManager(Path(sys.argv[1]))
manager.start_run("crash", 1 << 22, 0, 20)
Path.replace = lambda self, target: os._exit(73)
manager.complete_run("crash")
"""
    child = subprocess.run([sys.executable, "-B", "-c", code, str(state_path)],
                           cwd=MODULE_PATH.parent, timeout=10)
    assert child.returncode == 73
    manager = RECOVERY.RecoveryManager(state_path)
    assert manager.read_state()["state"] == "active"
    with pytest.raises(RECOVERY.RecoveryError):
        manager.start_run("overwrite", 1 << 22, 0, 20)
    result = manager.recover_after_restart()
    assert result == {"state": "read_only_standby", "reason": "unclean_shutdown",
                      "previous_run_id": "crash"}
    assert manager.recover_after_restart() == result
    manager.start_run("new", 1 << 22, 0, 20)
    manager.complete_run("new")
    assert manager.read_state()["state"] == "complete"


@pytest.mark.parametrize("bad", [b'{"state":', b'{"state":"active"}', b'{"state":"running"}',
                                 b'{"state":"read_only_standby","reason":"unclean_shutdown"}',
                                 b'{"state":"active","run_id":"x","record_bytes":-1}',
                                 b'[]', b'\xff'])
def test_corrupt_state_preserved_and_fails_closed(tmp_path: Path, bad: bytes) -> None:
    path = tmp_path / "run.json"
    path.write_bytes(bad)
    manager = RECOVERY.RecoveryManager(path)
    assert manager.recover_after_restart() == {
        "state": "read_only_standby", "reason": "invalid_state"
    }
    with pytest.raises(RECOVERY.RecoveryError):
        manager.start_run("next", 1 << 22, 0, 20)
    assert path.read_bytes() == bad


@pytest.mark.parametrize("depth, size", [(-1, 0), (0, -1), (0, 1 << 23)])
def test_invalid_resource_estimate_rejected(tmp_path: Path, depth: int, size: int) -> None:
    manager = RECOVERY.RecoveryManager(tmp_path / "run.json")
    with pytest.raises(RECOVERY.RecoveryError):
        manager.start_run("bad", 1 << 22, depth, size)
    assert not manager.state_path.exists()


@pytest.mark.parametrize("prefix", ["", "*", "../", "sub/", "log?", "x\\"])
def test_rotation_rejects_ambiguous_prefix(tmp_path: Path, prefix: str) -> None:
    with pytest.raises(ValueError):
        RECOVERY.rotate_logs(tmp_path, prefix, 2)


def test_rotation_same_timestamp_is_deterministic_and_skips_directories(tmp_path: Path) -> None:
    for name in ("run-2.log", "run-3.log", "run-1.log", "other.log"):
        path = tmp_path / name
        path.write_text(name, encoding="utf-8")
        os.utime(path, (100, 100))
    (tmp_path / "run-4.log").mkdir()
    assert RECOVERY.rotate_logs(tmp_path, "run-", 2) == [tmp_path / "run-1.log"]
    assert (tmp_path / "other.log").is_file()
    assert (tmp_path / "run-4.log").is_dir()


def test_sync_failure_does_not_publish_tail(tmp_path: Path, monkeypatch) -> None:
    """模拟写回失败，保留上次有效状态并允许下次进程恢复。"""
    path = tmp_path / "status.json"
    manager = RECOVERY.RecoveryManager(path)
    manager.start_run("active-1", 1 << 22, 0, 100)
    previous = path.read_bytes()

    def fail_sync(fd: int) -> None:
        raise OSError("injected fsync failure")

    with monkeypatch.context() as local:
        local.setattr(RECOVERY.os, "fsync", fail_sync)
        with pytest.raises(OSError):
            manager.complete_run("active-1")
    assert path.read_bytes() == previous
    assert RECOVERY.RecoveryManager(path).recover_after_restart()["reason"] == "unclean_shutdown"
