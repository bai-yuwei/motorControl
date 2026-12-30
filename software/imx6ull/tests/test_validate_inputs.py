"""参数与场景校验测试。"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path


ROOT = Path(__file__).parents[3]
MODULE_PATH = ROOT / "software" / "imx6ull" / "tools" / "validate_inputs.py"
SPEC = importlib.util.spec_from_file_location("validate_inputs", MODULE_PATH)
assert SPEC is not None and SPEC.loader is not None
VALIDATOR = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(VALIDATOR)


def load_json(path: Path) -> dict:
    with path.open("r", encoding="utf-8") as stream:
        return json.load(stream)


def test_repository_inputs_are_valid() -> None:
    params = load_json(ROOT / "sims" / "params" / "params.json")
    scenario = load_json(ROOT / "sims" / "params" / "scenarios" / "step_2_6_smoke.json")
    assert VALIDATOR.validate_parameters(params) == []
    assert VALIDATOR.validate_scenario(scenario) == []


def test_parameters_reject_missing_version_and_non_finite_value() -> None:
    params = load_json(ROOT / "sims" / "params" / "params.json")
    params.pop("param_version")
    params["plant"]["bus_voltage"] = float("nan")
    errors = VALIDATOR.validate_parameters(params)
    assert any("param_version" in error for error in errors)
    assert any("bus_voltage" in error for error in errors)


def test_scenario_requires_bench_license_when_not_simulation_only() -> None:
    scenario = load_json(ROOT / "sims" / "params" / "scenarios" / "step_2_6_smoke.json")
    scenario["simulation_only"] = False
    errors = VALIDATOR.validate_scenario(scenario)
    assert any("bench_license" in error for error in errors)


def test_scenario_rejects_invalid_timing_and_excitation() -> None:
    scenario = load_json(ROOT / "sims" / "params" / "scenarios" / "step_2_6_smoke.json")
    scenario["dt"] = 0.0
    scenario["duration_steps"] = 0
    scenario["excitation"]["type"] = "pwm"
    errors = VALIDATOR.validate_scenario(scenario)
    assert any("dt" in error for error in errors)
    assert any("duration_steps" in error for error in errors)
    assert any("excitation.type" in error for error in errors)
