"""参数提交和场景执行测试。"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import sys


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
