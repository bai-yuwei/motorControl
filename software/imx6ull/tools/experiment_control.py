"""参数版本管理和场景执行的离线编排工具。"""

from __future__ import annotations

import copy
import math
from collections import deque
from enum import Enum
from threading import Condition, Lock, Thread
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
        self._previous: dict[str, Any] | None = None

    @property
    def active_version(self) -> str:
        """返回当前生效参数版本。"""

        return str(self._active["param_version"])

    def read_active(self) -> dict[str, Any]:
        """返回生效参数快照。"""

        return copy.deepcopy(self._active)

    def begin_candidate(self, candidate: Mapping[str, Any]) -> None:
        """校验并暂存候选参数，不改变生效参数。"""

        # 新的准备请求取代旧候选，即使本次校验失败也不能再提交旧候选。
        self._candidate = None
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
        self._previous, self._active = self._active, self._candidate
        self._candidate = None
        return self.active_version

    def rollback_last_commit(self) -> str:
        """离线恢复上一次提交前的完整快照，丢弃未提交候选，禁止反复切换。"""
        if self._previous is None:
            raise ExperimentError("没有可回退的参数版本")
        self._active, self._previous = self._previous, None
        self._candidate = None
        return self.active_version

    def abort_candidate(self) -> None:
        """丢弃候选参数并保持原版本。"""

        self._candidate = None

    def reset_to_default(self) -> None:
        """模拟复位后的默认参数恢复。"""

        self._active = copy.deepcopy(self._default)
        self._previous = None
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


class _SampleWriter:
    """单生产者的离线写盘线程，队列锁只保护入队和取样，不覆盖文件操作。"""

    def __init__(self, write: Callable[[int, float], None], capacity: int) -> None:
        if type(capacity) is not int or capacity < 1:
            raise ExperimentError("队列容量必须为正整数")
        self._write = write
        self._capacity = capacity
        self._queue: deque[tuple[int, float]] = deque()
        self._ready = Condition()
        self._closing = False
        self._error: Exception | None = None
        self._worker = Thread(target=self._drain, name="simulation-writer", daemon=True)
        self._worker.start()

    def submit(self, step: int, value: float) -> None:
        """提交一拍，队满或写失败立即通知生产者。"""
        with self._ready:
            if self._error is not None:
                raise self._error
            if len(self._queue) >= self._capacity:
                raise ExperimentError("写盘队列已满")
            self._queue.append((step, value))
            self._ready.notify()

    def _drain(self) -> None:
        try:
            while True:
                with self._ready:
                    self._ready.wait_for(lambda: self._queue or self._closing)
                    if not self._queue:
                        return
                    sample = self._queue.popleft()
                self._write(*sample)
        except Exception as exc:
            with self._ready:
                self._error = exc

    def finish(self) -> None:
        """结束生产并核对尾样本。超时不得把本轮标记为完成。"""
        with self._ready:
            self._closing = True
            self._ready.notify()
        self._worker.join(timeout=5)
        if self._worker.is_alive():
            with self._ready:
                self._queue.clear()
            raise TimeoutError("写盘线程未结束")
        if self._error is not None:
            raise self._error


class ScenarioExecutor:
    """执行仿真场景，保存每拍激励和终止原因。"""

    def __init__(self) -> None:
        self.state = ExecutorState.IDLE
        self.scenario: dict[str, Any] | None = None
        self.mode: str | None = None
        self.stop_reason: str | None = None
        self.outputs: list[float] = []
        self._state_lock = Lock()
        self._on_stop: Callable[[], None] | None = None
        self._executing = False

    def load(self, scenario: Mapping[str, Any]) -> None:
        """校验并加载场景，清除上一轮执行状态。"""

        errors = validate_scenario(scenario)
        if errors:
            raise ExperimentError("场景无效: " + "; ".join(errors))
        with self._state_lock:
            if self._executing:
                raise ExperimentError("上一轮场景仍在执行或收尾")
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

        self._signal_stop(reason, ExecutorState.STOPPED)

    def _signal_stop(self, reason: str, state: ExecutorState) -> None:
        """人工停止和写入失败共用一次通知，回调不持有状态锁或写盘锁。"""
        with self._state_lock:
            if state == ExecutorState.STOPPED and self.state not in (
                    ExecutorState.AUTHORIZED, ExecutorState.RUNNING):
                return
            self.stop_reason = reason
            self.state = state
            callback, self._on_stop = self._on_stop, None
        if callback is not None:
            callback()

    def run(self, on_sample: Callable[[int, float], None] | None = None) -> list[float]:
        """按固定步长生成激励，回调失败时中止本轮。"""

        return self._run(on_sample)

    def run_recorded(self, write_sample: Callable[[int, float], None],
                     on_stop: Callable[[], None], *, capacity: int = 128) -> list[float]:
        """只执行已授权的仿真。故障时生产者先调用停止回调，再等待写盘收尾。"""
        if not callable(write_sample) or not callable(on_stop):
            raise ExperimentError("写入和停止回调必须可调用")
        return self._run(write_sample, on_stop, capacity)

    def _run(self, on_sample: Callable[[int, float], None] | None,
             on_stop: Callable[[], None] | None = None, capacity: int = 128) -> list[float]:
        writer = None
        with self._state_lock:
            if self.state != ExecutorState.AUTHORIZED or self.scenario is None:
                raise ExperimentError("场景尚未授权")
            if on_stop is not None:
                if self.mode != "simulation" or on_sample is None:
                    raise ExperimentError("只允许已授权的仿真场景异步记录")
                writer = _SampleWriter(on_sample, capacity)
                on_sample = writer.submit
            self._on_stop = on_stop
            self._executing = True
            self.state = ExecutorState.RUNNING
            self.outputs = []
        try:
            return self._produce(on_sample, writer)
        finally:
            with self._state_lock:
                self._executing = False
                self._on_stop = None

    def _produce(self, on_sample: Callable[[int, float], None] | None,
                 writer: _SampleWriter | None) -> list[float]:
        """在生产者线程生成样本，停止通知优先于等待后台线程。"""
        finishing = False
        try:
            dt = float(self.scenario["dt"])
            duration_steps = int(self.scenario["duration_steps"])
            excitation = self.scenario["excitation"]
            for step in range(duration_steps):
                if self.state != ExecutorState.RUNNING:
                    break
                value = self._reference_value(step, dt, excitation)
                self.outputs.append(value)
                if on_sample is not None:
                    on_sample(step, value)
            if writer is not None:
                finishing = True
                writer.finish()
        except Exception as exc:
            reason = (str(exc) if isinstance(exc, ExperimentError)
                      else f"callback_error:{type(exc).__name__}")
            try:
                self._signal_stop(reason, ExecutorState.ABORTED)
            finally:
                if writer is not None and not finishing:
                    try:
                        writer.finish()
                    except Exception as tail_error:
                        if tail_error is not exc:
                            self.stop_reason += f",tail_error:{type(tail_error).__name__}"
            raise ExperimentError(self.stop_reason) from exc
        with self._state_lock:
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
