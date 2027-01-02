"""资源上限、日志轮换和异常恢复的离线原型。"""

from __future__ import annotations

import json
import os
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
        with temporary.open("w", encoding="utf-8") as stream:
            json.dump(state, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        temporary.replace(self.state_path)

    def start_run(self, run_id: str, free_bytes: int, queue_depth: int, record_bytes: int) -> None:
        """检查资源并登记活动试验。"""

        if not isinstance(run_id, str) or not run_id.strip():
            raise RecoveryError("run_id 不能为空")
        if any(type(v) is not int or v < 0 for v in (free_bytes, queue_depth, record_bytes)):
            raise RecoveryError("资源估算必须是非负整数")
        if free_bytes < max(self.limits.min_free_bytes, record_bytes):
            raise RecoveryError("可用磁盘空间不足")
        if queue_depth > self.limits.max_queue_depth:
            raise RecoveryError("记录队列超过上限")
        if record_bytes > self.limits.max_record_bytes:
            raise RecoveryError("预计记录大小超过上限")
        if self.read_state()["state"] == "active":
            raise RecoveryError("存在活动试验，请先结束或执行重启恢复")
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

        try:
            with self.state_path.open("r", encoding="utf-8") as stream:
                value = json.load(stream)
        except FileNotFoundError:
            return {"state": "read_only_standby", "reason": "no_state"}
        except (ValueError, RecursionError) as exc:
            raise RecoveryError("状态文件无法解析") from exc
        if not isinstance(value, dict) or value.get("state") not in (
                "active", "complete", "read_only_standby"):
            raise RecoveryError("状态文件格式错误")
        if value["state"] in ("active", "complete"):
            run_id = value.get("run_id")
            if not isinstance(run_id, str) or not run_id.strip():
                raise RecoveryError("状态文件缺少试验编号")
            if type(value.get("record_bytes")) is not int or value["record_bytes"] < 0:
                raise RecoveryError("状态文件中的记录大小无效")
        elif value.get("reason") == "unclean_shutdown":
            previous = value.get("previous_run_id")
            if not isinstance(previous, str) or not previous.strip():
                raise RecoveryError("恢复记录缺少上次试验编号")
        return value

    def recover_after_restart(self) -> dict:
        """把未完成试验恢复为只读待机，并保留原因。"""

        try:
            state = self.read_state()
        except RecoveryError:
            # 保留损坏的文件，后续 start_run 同样拒绝覆盖。
            return {"state": "read_only_standby", "reason": "invalid_state"}
        if state.get("state") == "active":
            recovered = {"state": "read_only_standby", "reason": "unclean_shutdown",
                         "previous_run_id": state.get("run_id")}
            self._write_state(recovered)
            return recovered
        if state.get("state") == "read_only_standby" and state.get("reason") == "unclean_shutdown":
            return state
        return {"state": "read_only_standby", "reason": "restart", "previous_state": state.get("state")}


def rotate_logs(directory: Path, prefix: str, max_files: int) -> list[Path]:
    """仅轮换指定目录内同一前缀的普通日志，同一时间按文件名降序保留。"""

    if type(max_files) is not int or max_files < 1:
        raise ValueError("max_files 必须为正数")
    if not prefix.strip() or any(ch in prefix for ch in "/\\*?[]"):
        raise ValueError("日志前缀不能为空或含路径、通配符")
    candidates = (path for path in directory.iterdir()
                  if path.name.startswith(prefix) and path.name.endswith(".log")
                  and not path.is_symlink() and path.is_file())
    files = sorted(candidates, key=lambda path: (path.stat().st_mtime_ns, path.name), reverse=True)
    removed = files[max_files:]
    for path in removed:
        path.unlink()
    return removed
