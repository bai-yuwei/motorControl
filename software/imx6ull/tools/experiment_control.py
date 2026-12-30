"""参数版本管理和场景执行的离线编排工具。"""

from __future__ import annotations

import copy
import math
from enum import Enum
from typing import Any, Callable, Mapping

from validate_inputs import validate_parameters, validate_scenario


class ExperimentError(ValueError):
    """输入、状态或授权条件不满足。"""


class ParameterStore:
    """维护默认参数、生效参数和一次候选提交。"""

    def __init__(self, default: Mapping[str, Any]) -> None:
        errors = validate_parameters(default)
        if errors:
            raise ExperimentError("默认参数无效: " + "; ".join(errors))
        self._default = copy.deepcopy(dict(default))
        self._active = copy.deepcopy(dict(default))
        self._candidate: dict[str, Any] | None = None

    @property
    def active_version(self) -> str:
        """返回当前生效参数版本。"""

        return str(self._active["param_version"])

    def read_active(self) -> dict[str, Any]:
        """返回生效参数快照。"""

        return copy.deepcopy(self._active)

    def begin_candidate(self, candidate: Mapping[str, Any]) -> None:
        """校验并暂存候选参数，不改变生效参数。"""

        errors = validate_parameters(candidate)
        if errors:
            raise ExperimentError("候选参数无效: " + "; ".join(errors))
        if candidate["schema_version"] != self._active["schema_version"]:
            raise ExperimentError("候选参数 schema_version 不匹配")
        if candidate["param_version"] == self._active["param_version"]:
            raise ExperimentError("候选参数版本必须变化")
        self._candidate = copy.deepcopy(dict(candidate))

    def commit_candidate(self) -> str:
        """原子切换候选参数并返回新版本。"""

        if self._candidate is None:
            raise ExperimentError("没有待提交候选参数")
        self._active = self._candidate
        self._candidate = None
        return self.active_version

    def abort_candidate(self) -> None:
        """丢弃候选参数并保持原版本。"""

        self._candidate = None

    def reset_to_default(self) -> None:
        """模拟复位后的默认参数恢复。"""

        self._active = copy.deepcopy(self._default)
        self._candidate = None


class ExecutorState(Enum):
    """场景执行状态。"""

    IDLE = "idle"
    LOADED = "loaded"
    AUTHORIZED = "authorized"
    RUNNING = "running"
    STOPPED = "stopped"
    COMPLETED = "completed"
    ABORTED = "aborted"


class ScenarioExecutor:
    """执行仿真场景，保存每拍激励和终止原因。"""

    def __init__(self) -> None:
        self.state = ExecutorState.IDLE
        self.scenario: dict[str, Any] | None = None
        self.mode: str | None = None
        self.stop_reason: str | None = None
        self.outputs: list[float] = []

    def load(self, scenario: Mapping[str, Any]) -> None:
        """校验并加载场景，清除上一轮执行状态。"""

        errors = validate_scenario(scenario)
        if errors:
            raise ExperimentError("场景无效: " + "; ".join(errors))
        self.scenario = copy.deepcopy(dict(scenario))
        self.mode = None
        self.stop_reason = None
        self.outputs = []
        self.state = ExecutorState.LOADED

    def authorize(self, *, simulation: bool = False, bench_license: str | None = None) -> None:
        """为仿真或已登记台架场景建立一次人工授权。"""

        if self.state != ExecutorState.LOADED or self.scenario is None:
            raise ExperimentError("场景尚未加载")
        if self.scenario["simulation_only"]:
            if not simulation:
                raise ExperimentError("simulation_only 场景只能进入仿真模式")
            self.mode = "simulation"
        else:
            if not bench_license or bench_license != self.scenario.get("bench_license"):
                raise ExperimentError("台架场景需要匹配的 bench_license")
            self.mode = "bench"
        self.state = ExecutorState.AUTHORIZED

    def stop(self, reason: str = "operator_stop") -> None:
        """停止当前场景并保留已生成的前缀。"""

        if self.state in {ExecutorState.AUTHORIZED, ExecutorState.RUNNING}:
            self.stop_reason = reason
            self.state = ExecutorState.STOPPED

    def run(self, on_sample: Callable[[int, float], None] | None = None) -> list[float]:
        """按固定步长生成激励，回调失败时中止本轮。"""

        if self.state != ExecutorState.AUTHORIZED or self.scenario is None:
            raise ExperimentError("场景尚未授权")
        self.state = ExecutorState.RUNNING
        self.outputs = []
        dt = float(self.scenario["dt"])
        duration_steps = int(self.scenario["duration_steps"])
        excitation = self.scenario["excitation"]
        try:
            for step in range(duration_steps):
                if self.state != ExecutorState.RUNNING:
                    break
                value = self._reference_value(step, dt, excitation)
                self.outputs.append(value)
                if on_sample is not None:
                    on_sample(step, value)
        except Exception as exc:
            self.stop_reason = f"callback_error:{type(exc).__name__}"
            self.state = ExecutorState.ABORTED
            raise ExperimentError(self.stop_reason) from exc
        if self.state == ExecutorState.RUNNING:
            self.state = ExecutorState.COMPLETED
            self.stop_reason = "completed"
        return list(self.outputs)

    @staticmethod
    def _reference_value(step: int, dt: float, excitation: Mapping[str, Any]) -> float:
        """计算场景激励值，不接触控制输出。"""

        if not excitation.get("enable", False) or step < int(excitation.get("t0_steps", 0)):
            return 0.0
        amplitude = float(excitation.get("amplitude", 0.0))
        elapsed = step - int(excitation.get("t0_steps", 0))
        kind = excitation["type"]
        if kind == "step":
            return amplitude
        if kind == "ramp":
            return amplitude * elapsed * dt
        if kind == "sine":
            frequency = float(excitation.get("frequency_hz", 1.0))
            return amplitude * math.sin(2.0 * math.pi * frequency * elapsed * dt)
        if kind == "sweep":
            start = float(excitation.get("frequency_start_hz", 1.0))
            end = float(excitation.get("frequency_end_hz", start))
            fraction = elapsed / max(1.0, float(excitation.get("duration_steps", elapsed + 1)))
            frequency = start + (end - start) * min(1.0, fraction)
            return amplitude * math.sin(2.0 * math.pi * frequency * elapsed * dt)
        raise ExperimentError(f"不支持的激励类型: {kind}")
