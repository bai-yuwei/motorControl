"""资源上限、日志轮换和异常恢复的离线原型。"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path


class RecoveryError(RuntimeError):
    """资源或状态恢复失败。"""


@dataclass(frozen=True)
class ResourceLimits:
    """一次试验允许使用的主机资源上限。"""

    min_free_bytes: int = 1 << 20
    max_queue_depth: int = 128
    max_record_bytes: int = 64 << 20


class RecoveryManager:
    """用原子状态文件记录试验生命周期。"""

    def __init__(self, state_path: Path, limits: ResourceLimits | None = None) -> None:
        self.state_path = state_path
        self.limits = limits or ResourceLimits()

    def _write_state(self, state: dict) -> None:
        temporary = self.state_path.with_suffix(self.state_path.suffix + ".tmp")
        temporary.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        temporary.replace(self.state_path)

    def start_run(self, run_id: str, free_bytes: int, queue_depth: int, record_bytes: int) -> None:
        """检查资源并登记活动试验。"""

        if not run_id:
            raise RecoveryError("run_id 不能为空")
        if free_bytes < self.limits.min_free_bytes:
            raise RecoveryError("可用磁盘空间不足")
        if queue_depth > self.limits.max_queue_depth:
            raise RecoveryError("记录队列超过上限")
        if record_bytes > self.limits.max_record_bytes:
            raise RecoveryError("预计记录大小超过上限")
        self._write_state({"state": "active", "run_id": run_id, "record_bytes": record_bytes})

    def complete_run(self, run_id: str) -> None:
        """标记试验完整结束。"""

        state = self.read_state()
        if state.get("state") != "active" or state.get("run_id") != run_id:
            raise RecoveryError("活动试验不匹配")
        state["state"] = "complete"
        self._write_state(state)

    def read_state(self) -> dict:
        """读取当前状态，缺失时返回只读待机。"""

        if not self.state_path.exists():
            return {"state": "read_only_standby", "reason": "no_state"}
        with self.state_path.open("r", encoding="utf-8") as stream:
            value = json.load(stream)
        if not isinstance(value, dict):
            raise RecoveryError("状态文件格式错误")
        return value

    def recover_after_restart(self) -> dict:
        """把未完成试验恢复为只读待机，并保留原因。"""

        state = self.read_state()
        if state.get("state") == "active":
            recovered = {"state": "read_only_standby", "reason": "unclean_shutdown",
                         "previous_run_id": state.get("run_id")}
            self._write_state(recovered)
            return recovered
        return {"state": "read_only_standby", "reason": "restart", "previous_state": state.get("state")}


def rotate_logs(directory: Path, prefix: str, max_files: int) -> list[Path]:
    """保留最新的日志文件并返回删除列表。"""

    if max_files < 1:
        raise ValueError("max_files 必须为正数")
    files = sorted(directory.glob(f"{prefix}*.log"), key=lambda path: path.stat().st_mtime, reverse=True)
    removed = files[max_files:]
    for path in removed:
        path.unlink()
    return removed
