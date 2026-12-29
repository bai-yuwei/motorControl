"""校验离线仿真参数和场景，阻止未审查配置进入上板前流程。"""

import argparse
from dataclasses import fields
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from sims.plant.params import DT, PlantParams


class ConfigError(ValueError):
    """配置契约错误。"""


# 按 plant_model §4.2 核对离线候选值。v0.18 的摆杆质量采用新基线，
# 旧表的 20 g 下界已失效，未实测前只检查质量为正。
RANGES = {
    "bus_voltage": (11, 13), "R_a": (4, 9), "L_a": (0.0005, 0.003),
    "K_t": (0.02, 0.05), "K_e": (0.02, 0.05), "J_m": (0.5e-5, 3e-5),
    "B_v": (0.3e-5, 5e-5), "gear_ratio": (56, 56), "pulley_r": (0.006, 0.008),
    "k_t": (1e4, 1e5), "c_t": (5, 100), "mu_sh": (0.05, 0.4),
    "v_strib": (0.001, 0.05), "tau_st_sh": (0.1, 2), "J_j": (3e-5, 1.5e-4),
    "L_c": (0.02, 0.06), "k_s": (0.05, 1), "tau_pre": (0.005, 0.08),
    "theta_contact": (0.3, 1), "b_j": (0.3e-4, 3e-4), "tau_cj": (0.5e-3, 8e-3),
    "k_env": (0.1, 10), "c_env": (0, 0.5), "u_dz": (0.01, 0.08),
    "enc_m_counts": (2464, 2464), "enc_j_bits": (12, 12),
}
EXCITATION_FIELDS = {
    "step": {"amplitude"},
    "ramp": {"slope"},
    "sine": {"amplitude", "freq_hz", "n_cycles"},
    "chirp": {"amplitude", "f0_hz", "f1_hz", "duration_steps"},
}


def _finite(value: Any, name: str) -> None:
    if type(value) in (int, float) and -sys.float_info.max <= value <= sys.float_info.max:
        return
    raise ConfigError(f"{name} 必须是有限数值")


def _integer(value: Any, name: str, low: int, high: int) -> None:
    if type(value) is not int or not low <= value <= high:
        raise ConfigError(f"{name} 必须是 [{low}, {high}] 内的整数")


def _object(data: Any, name: str, required: set, optional: tuple = ()) -> None:
    if not isinstance(data, dict):
        raise ConfigError(f"{name} 必须是对象")
    if missing := required - data.keys():
        raise ConfigError(f"{name} 缺少必填字段 {sorted(missing)}")
    if unknown := data.keys() - required - set(optional):
        raise ConfigError(f"{name} 存在未知字段 {sorted(unknown)}")
    for key in ("_note", "notes"):
        if key in data and not isinstance(data[key], str):
            raise ConfigError(f"{name}.{key} 必须是字符串")


def _unique(pairs: list) -> dict:
    data = {}
    for key, value in pairs:
        if key in data:
            raise ConfigError(f"重复 JSON 字段 {key}")
        data[key] = value
    return data


def _load(path: str | Path) -> dict[str, Any]:
    try:
        with Path(path).open(encoding="utf-8") as stream:
            return json.load(stream, object_pairs_hook=_unique)
    except (OSError, ValueError, RecursionError) as exc:
        raise ConfigError(f"无法读取 JSON 配置 {path}，{exc}") from exc


def _plant(data: dict, *, partial: bool) -> None:
    schema = {field.name: field.type for field in fields(PlantParams)}
    group = "overrides" if partial else "plant"
    _object(data, group, set() if partial else set(schema), tuple(schema))
    for key, value in data.items():
        name = f"{group}.{key}"
        if schema[key] is float:
            _finite(value, name)
        elif type(value) is not schema[key]:
            raise ConfigError(f"{name} 类型错误")
        if key in RANGES:
            low, high = RANGES[key]
            if not low <= value <= high:
                raise ConfigError(f"{name} 超出量程 [{low}, {high}]")
        if key in {"m", "g"} and value <= 0:
            raise ConfigError(f"{name} 必须为正")
    try:
        PlantParams.from_dict(data)
    except ValueError as exc:
        raise ConfigError(str(exc)) from exc


def validate_params_document(data: dict[str, Any]) -> str:
    """校验完整参数文档并返回 param_version，禁止缺项借用模型默认值。"""
    _object(data, "参数文档", {"schema_version", "param_version", "controller", "plant"},
            ("_note",))
    if data["schema_version"] != "1.0":
        raise ConfigError("schema_version 必须为 '1.0'")
    version = data["param_version"]
    if not isinstance(version, str) or not version.strip():
        raise ConfigError("param_version 必须是非空字符串")
    _object(data["controller"], "controller", set(), ("_note",))
    _plant(data["plant"], partial=False)
    return version


def _amplitude(value: Any, name: str) -> None:
    _finite(value, name)
    if not -1 <= value <= 1:
        raise ConfigError(f"{name} 须在 [-1, 1] 内")


def _excitation(item: dict, duration: int) -> None:
    kind = item.get("type") if isinstance(item, dict) else None
    if not isinstance(kind, str) or kind not in EXCITATION_FIELDS:
        raise ConfigError("excitation.type 不受支持")
    keys = EXCITATION_FIELDS[kind]
    _object(item, "excitation", {"type", "enable", "t0_steps"} | keys)
    if type(item["enable"]) is not bool:
        raise ConfigError("excitation.enable 必须是布尔值")
    _integer(item["t0_steps"], "t0_steps", 0, duration - 1)
    remaining = duration - item["t0_steps"]
    if kind == "ramp":
        _finite(item["slope"], "slope")
        return
    _amplitude(item["amplitude"], "excitation.amplitude")
    for key in keys & {"freq_hz", "f0_hz", "f1_hz"}:
        _finite(item[key], key)
        if not 0 < item[key] < 0.5 / DT:
            raise ConfigError(f"{key} 须为正且低于采样频率的一半")
    if kind == "chirp":
        _integer(item["duration_steps"], "chirp.duration_steps", 1, remaining)
    if kind == "sine":
        _integer(item["n_cycles"], "n_cycles", 1, remaining)
        if item["n_cycles"] > remaining * DT * item["freq_hz"]:
            raise ConfigError("正弦周期超过剩余拍数")


def validate_scenario_document(data: dict[str, Any], param_version: str | None = None) -> None:
    """校验 D17 仿真场景，成功也不授予任何台架许可。"""
    required = {"scenario_version", "simulation_only", "dt", "duration_steps",
                "excitation", "disturbances", "overrides"}
    _object(data, "场景", required, ("_note", "notes", "param_version"))
    if data["scenario_version"] != "1.1":
        raise ConfigError("scenario_version 必须为 '1.1'")
    if data["simulation_only"] is not True:
        raise ConfigError("上板前场景必须设置 simulation_only=true")
    if "param_version" in data and (not param_version or data["param_version"] != param_version):
        raise ConfigError("场景 param_version 与参数文档不一致")
    _finite(data["dt"], "dt")
    if data["dt"] != DT:
        raise ConfigError(f"dt 必须为 {DT} s")
    duration = data["duration_steps"]
    _integer(duration, "duration_steps", 1, 0xFFFFFFFF)
    _excitation(data["excitation"], duration)
    if not isinstance(data["disturbances"], list):
        raise ConfigError("disturbances 必须是数组")
    for index, pulse in enumerate(data["disturbances"]):
        name = f"disturbances[{index}]"
        _object(pulse, name, {"t_steps", "duration_steps", "amplitude"})
        _integer(pulse["t_steps"], f"{name}.t_steps", 0, duration - 1)
        _integer(pulse["duration_steps"], f"{name}.duration_steps", 1,
                 duration - pulse["t_steps"])
        _amplitude(pulse["amplitude"], f"{name}.amplitude")
    _plant(data["overrides"], partial=True)


def validate_files(params: str | Path, scenario: str | Path) -> None:
    """依次验证一组参数和场景文件。"""
    version = validate_params_document(_load(params))
    validate_scenario_document(_load(scenario), version)


def main() -> int:
    """命令行验证通过返回 0，配置错误返回 2。"""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--params", required=True)
    parser.add_argument("--scenario", required=True)
    args = parser.parse_args()
    try:
        validate_files(args.params, args.scenario)
    except ConfigError as exc:
        print(f"配置校验失败: {exc}", file=sys.stderr)
        return 2
    print("参数与场景校验通过，仅限离线仿真，禁止实机下发")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
