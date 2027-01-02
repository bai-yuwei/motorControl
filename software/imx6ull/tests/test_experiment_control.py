"""参数提交和场景执行测试。"""

from __future__ import annotations

import importlib.util
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import sys
from threading import Event
import time

import pytest


ROOT = Path(__file__).parents[3]
TOOLS = ROOT / "software" / "imx6ull" / "tools"
sys.path.insert(0, str(TOOLS))


def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


validator = load_module("validate_inputs_for_experiment", TOOLS / "validate_inputs.py")
experiment = load_module("experiment_control", TOOLS / "experiment_control.py")


def load_json(path: Path) -> dict:
    with path.open("r", encoding="utf-8") as stream:
        return json.load(stream)


def test_parameter_candidate_commit_abort_and_reset() -> None:
    params = load_json(ROOT / "sims" / "params" / "params.json")
    store = experiment.ParameterStore(params)
    candidate = store.read_active()
    candidate["param_version"] = "0.18-rig-candidate"
    candidate["plant"]["bus_voltage"] = 11.5
    store.begin_candidate(candidate)
    assert store.active_version == "0.18-rig"
    assert store.commit_candidate() == "0.18-rig-candidate"
    assert store.read_active()["plant"]["bus_voltage"] == 11.5
    store.abort_candidate()
    store.reset_to_default()
    assert store.active_version == "0.18-rig"


def test_invalid_candidate_does_not_change_active_version() -> None:
    params = load_json(ROOT / "sims" / "params" / "params.json")
    store = experiment.ParameterStore(params)
    candidate = store.read_active()
    candidate["param_version"] = "0.18-rig-bad"
    candidate["plant"].pop("bus_voltage")
    try:
        store.begin_candidate(candidate)
    except experiment.ExperimentError:
        pass
    else:
        raise AssertionError("缺少必需字段的候选参数应被拒绝")
    assert store.active_version == "0.18-rig"


def test_invalid_replacement_cannot_commit_stale_candidate() -> None:
    """第二份候选校验失败后，提交不得意外应用前一份候选。"""
    params = load_json(ROOT / "sims/params/params.json")
    store = experiment.ParameterStore(params)
    store.begin_candidate(dict(params, param_version="pending"))
    with pytest.raises(experiment.ExperimentError):
        store.begin_candidate(dict(params, param_version="invalid", schema_version="other"))
    with pytest.raises(experiment.ExperimentError):
        store.commit_candidate()
    assert store.read_active() == params


def test_rejected_commit_preserves_rollback_target() -> None:
    params = load_json(ROOT / "sims/params/params.json")
    store = experiment.ParameterStore(params)
    store.begin_candidate(dict(params, param_version="one"))
    store.commit_candidate()
    with pytest.raises(experiment.ExperimentError):
        store.begin_candidate(dict(params, param_version="one"))
    assert store.active_version == "one"
    assert store.rollback_last_commit() == params["param_version"]
    assert store.read_active() == params


def test_rollback_restores_previous_snapshot_once_and_reset_discards_history() -> None:
    """连续提交后回退到上次生效值，复位后不可继续回退。"""
    params = load_json(ROOT / "sims/params/params.json")
    store = experiment.ParameterStore(params)
    first = store.read_active()
    first["param_version"] = "one"
    first["plant"]["bus_voltage"] = 11.75
    store.begin_candidate(first)
    first["plant"]["bus_voltage"] = -1
    store.commit_candidate()
    snapshot = store.read_active()
    assert snapshot["plant"]["bus_voltage"] == 11.75
    second = store.read_active()
    second["param_version"] = "two"
    second["plant"]["bus_voltage"] = 10.5
    store.begin_candidate(second)
    store.commit_candidate()
    store.begin_candidate(dict(second, param_version="pending"))
    assert store.rollback_last_commit() == "one"
    assert store.read_active() == snapshot
    with pytest.raises(experiment.ExperimentError):
        store.commit_candidate()
    with pytest.raises(experiment.ExperimentError):
        store.rollback_last_commit()
    store.begin_candidate(second)
    store.commit_candidate()
    store.reset_to_default()
    with pytest.raises(experiment.ExperimentError):
        store.rollback_last_commit()
    assert store.read_active() == params


def test_simulation_scenario_runs_and_stop_preserves_prefix() -> None:
    scenario = load_json(ROOT / "sims" / "params" / "scenarios" / "step_2_6_smoke.json")
    runner = experiment.ScenarioExecutor()
    runner.load(scenario)
    runner.authorize(simulation=True)
    values = runner.run()
    assert len(values) == scenario["duration_steps"]
    assert values[0] == 0.0
    assert values[scenario["excitation"]["t0_steps"]] == scenario["excitation"]["amplitude"]
    assert runner.state == experiment.ExecutorState.COMPLETED


def simulation_runner(steps: int) -> experiment.ScenarioExecutor:
    """仅使用离线场景，输出交给内存或临时文件。"""
    scenario = load_json(ROOT / "sims/params/scenarios/step_2_6_smoke.json")
    scenario["duration_steps"] = steps
    runner = experiment.ScenarioExecutor()
    runner.load(scenario)
    runner.authorize(simulation=True)
    return runner


def test_operator_stop_during_pending_tail_is_immediate_and_once() -> None:
    """即使剩余样本尚未写完，人工停止也只通知一次且不等待写入线程。"""
    runner = simulation_runner(1)
    writing = Event()
    release = Event()
    stops = []

    def write(step: int, value: float) -> None:
        writing.set()
        assert release.wait(3)

    with ThreadPoolExecutor(max_workers=1) as pool:
        result = pool.submit(runner.run_recorded, write, lambda: stops.append(runner.state))
        try:
            assert writing.wait(1)
            runner.stop()
            runner.stop()
            assert stops == [experiment.ExecutorState.STOPPED]
            assert not result.done()
            with pytest.raises(experiment.ExperimentError):
                runner.load(runner.scenario)
        finally:
            release.set()
        assert result.result(timeout=2) == [0.0]
    assert runner.state == experiment.ExecutorState.STOPPED
    assert runner.stop_reason == "operator_stop"
    runner.load(runner.scenario)
    assert runner.state == experiment.ExecutorState.LOADED


def test_offline_writer_rejects_bench_and_invalid_capacity() -> None:
    runner = simulation_runner(1)
    with pytest.raises(experiment.ExperimentError):
        runner.run_recorded(lambda *_: None, lambda: None, capacity=0)
    scenario = dict(runner.scenario, simulation_only=False, bench_license="mock")
    runner.load(scenario)
    runner.authorize(bench_license="mock")
    with pytest.raises(experiment.ExperimentError):
        runner.run_recorded(lambda *_: None, lambda: None)
    assert runner.outputs == []


def test_recorded_simulation_waits_for_tail_and_stops_on_disk_error() -> None:
    runner = simulation_runner(10)
    written = []
    stops = []

    def write(step: int, value: float) -> None:
        if step == 4:
            raise OSError("injected disk full")
        written.append(step)

    with pytest.raises(experiment.ExperimentError):
        runner.run_recorded(write, lambda: stops.append(runner.state))
    assert written == [0, 1, 2, 3]
    assert stops == [experiment.ExecutorState.ABORTED]
    assert runner.state == experiment.ExecutorState.ABORTED
    with pytest.raises(experiment.ExperimentError):
        runner.run()

    runner = simulation_runner(10)
    written.clear()
    runner.run_recorded(lambda step, value: written.append(step), lambda: stops.append("stop"))
    assert runner.state == experiment.ExecutorState.COMPLETED
    assert written == list(range(10))
    assert len(stops) == 1


def test_slow_writer_cannot_block_simulated_stop(tmp_path: Path) -> None:
    """写盘闸门保持关闭，队满后应先收到模拟 STOP 应答才允许继续写。"""
    from pseudo_terminal import FrameDecoder, LoopbackMcu
    from uart_session import ClientState, UartSessionClient

    class MemoryLink:
        def __init__(self):
            self.mcu = LoopbackMcu()
            self.reply = b""

        def write(self, data: bytes) -> int:
            frame, = FrameDecoder().feed(data, 0)
            self.reply = self.mcu.handle(frame).encode()
            return len(data)

        def read(self, max_bytes: int, timeout_ms: int) -> bytes:
            data, self.reply = self.reply[:max_bytes], self.reply[max_bytes:]
            return data

    client = UartSessionClient(MemoryLink(), 73)
    client.hello()
    client.grant_authority(100, now_ms=0)
    runner = simulation_runner(4000)
    writing = Event()
    release = Event()
    results = []
    path = tmp_path / "prefix.csv"

    def write(step: int, value: float) -> None:
        writing.set()
        if not release.wait(3):
            raise TimeoutError("写盘阻塞期间未收到停止")
        with path.open("a", encoding="utf-8") as stream:
            stream.write(f"{step},{value}\n")

    def stop() -> None:
        assert writing.wait(1)
        started = time.monotonic_ns()
        response = client.stop()
        results.append((response.status, client.state, (time.monotonic_ns() - started) / 1e6))
        assert not path.exists()
        release.set()

    try:
        with pytest.raises(experiment.ExperimentError, match="队列"):
            runner.run_recorded(write, stop, capacity=128)
    finally:
        release.set()
    assert runner.state == experiment.ExecutorState.ABORTED
    assert len(results) == 1 and results[0][:2] == (0, ClientState.STANDBY)
    assert not client.authority
    ticks = [int(row.split(",")[0]) for row in path.read_text().splitlines()]
    assert 128 <= len(ticks) <= 129
    assert ticks == list(range(len(ticks)))
    print(f"queue=128 prefix={len(ticks)} simulated_stop_ms={results[0][2]:.4f}")


def test_bench_scenario_requires_matching_license_and_callback_abort() -> None:
    scenario = load_json(ROOT / "sims" / "params" / "scenarios" / "step_2_6_smoke.json")
    scenario["simulation_only"] = False
    scenario["bench_license"] = "bench-approval-1"
    runner = experiment.ScenarioExecutor()
    runner.load(scenario)
    try:
        runner.authorize(bench_license="wrong")
    except experiment.ExperimentError:
        pass
    else:
        raise AssertionError("错误台架许可应被拒绝")
    runner.authorize(bench_license="bench-approval-1")

    def fail_on_second_sample(step: int, value: float) -> None:
        del value
        if step == 1:
            raise RuntimeError("injected")

    try:
        runner.run(fail_on_second_sample)
    except experiment.ExperimentError:
        pass
    else:
        raise AssertionError("回调错误应中止场景")
    assert runner.state == experiment.ExecutorState.ABORTED
    assert len(runner.outputs) == 2
