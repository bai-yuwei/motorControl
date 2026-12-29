import json
import math

import pytest

from software.stm32f411.tools.validate_config import (
    ConfigError,
    validate_files,
    validate_params_document,
    validate_scenario_document,
)


def _params():
    with open("sims/params/params.json", encoding="utf-8") as stream:
        return json.load(stream)


def _scenario():
    with open("sims/params/scenarios/step_2_6_smoke.json", encoding="utf-8") as stream:
        return json.load(stream)


def test_current_files_are_valid():
    validate_files("sims/params/params.json", "sims/params/scenarios/step_2_6_smoke.json")


def test_params_reject_unknown_and_nonfinite():
    data = _params()
    data["unexpected"] = 1
    with pytest.raises(ConfigError, match="未知字段"):
        validate_params_document(data)
    data = _params()
    data["plant"]["R_a"] = math.nan
    with pytest.raises(ConfigError, match="有限数值"):
        validate_params_document(data)


def test_scenario_rejects_hardware_and_wrong_dt():
    data = _scenario()
    data["simulation_only"] = False
    with pytest.raises(ConfigError, match="simulation_only"):
        validate_scenario_document(data, "0.18-rig")
    data = _scenario()
    data["dt"] = 0.002
    with pytest.raises(ConfigError, match="dt"):
        validate_scenario_document(data, "0.18-rig")


def test_scenario_version_link_and_required_fields():
    data = _scenario()
    data["param_version"] = "other"
    with pytest.raises(ConfigError, match="param_version"):
        validate_scenario_document(data, "0.18-rig")
    data = _scenario()
    del data["overrides"]
    with pytest.raises(ConfigError, match="必填字段"):
        validate_scenario_document(data, "0.18-rig")

@pytest.mark.parametrize("field,value", [
    ("R_a", True), ("m", -0.1), ("bus_voltage", 12000), ("L_a", 1.2),
    ("enable_delay", 1), ("delay_steps", 1.0), ("g", "9.8"), ("g", 10**500),
    ("enc_j_bits", 10), ("theta_eq", math.inf), ("invalid", 12),
])
def test_invalid_plant(field, value):
    data = _params()
    data["plant"][field] = value
    with pytest.raises(ConfigError):
        validate_params_document(data)


def test_incomplete_plant():
    data = _params()
    del data["plant"]["R_a"]
    with pytest.raises(ConfigError, match="R_a"):
        validate_params_document(data)


@pytest.mark.parametrize("excitation", [
    {"type": "step", "amplitude": -1},
    {"type": "ramp", "slope": -0.001},
    {"type": "sine", "amplitude": 1, "freq_hz": 10, "n_cycles": 40},
    {"type": "chirp", "amplitude": 0.1, "f0_hz": 50, "f1_hz": 1, "duration_steps": 4000},
])
def test_d17_excitation_and_overrides(excitation):
    data = _scenario()
    data["excitation"] = dict(excitation, t0_steps=0, enable=True)
    data["overrides"] = {"enable_env_contact": True, "delay_steps": 2}
    data["disturbances"] = [{"t_steps": 3999, "duration_steps": 1, "amplitude": -0.1}]
    validate_scenario_document(data)


@pytest.mark.parametrize("field,value", [
    ("scenario_version", "9.9"), ("simulation_only", 1), ("duration_steps", True),
    ("duration_steps", 0), ("param_version", None), ("dt", math.nan),
    ("overrides", {"secret": 12}), ("overrides", {"hx_rate": 20}),
    ("overrides", {"enable_delay": "false"}), ("overrides", {"R_a": math.inf}),
    ("disturbances", [{"t_steps": 3999, "duration_steps": 2, "amplitude": 0.2}]),
    ("disturbances", [{"t_steps": 1, "duration_steps": 2, "amplitude": math.nan}]),
    ("disturbances", [{}]),
])
def test_invalid_scenario_fields(field, value):
    data = _scenario()
    data[field] = value
    with pytest.raises(ConfigError):
        validate_scenario_document(data, "0.18-rig")


@pytest.mark.parametrize("changes", [
    {"type": "step", "amplitude": 1.1}, {"type": "step", "t0_steps": 4000},
    {"t0_steps": -1}, {"enable": 1}, {"typo": 1}, {"type": "ramp"},
    {"type": "sine", "freq_hz": 500, "n_cycles": 1},
    {"type": "sine", "freq_hz": 1, "n_cycles": 4},
    {"type": "chirp", "f0_hz": 1, "f1_hz": 3, "duration_steps": 3801},
    {"type": "chirp", "f0_hz": 0, "f1_hz": 3, "duration_steps": 10},
])
def test_invalid_excitation(changes):
    data = _scenario()
    data["excitation"].update(changes)
    with pytest.raises(ConfigError):
        validate_scenario_document(data)


def test_duplicate_json_keys(tmp_path):
    path = tmp_path / "bad.json"
    path.write_text('{"plant": {}, "plant": {}}', encoding="utf-8")
    with pytest.raises(ConfigError, match="重复"):
        validate_files(path, path)
