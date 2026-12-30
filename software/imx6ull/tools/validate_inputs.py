"""校验 i.MX6ULL 主机使用的参数与场景文件。"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from typing import Any, Mapping


REQUIRED_PLANT_FIELDS = {
    "bus_voltage",
    "u_dz",
    "R_a",
    "L_a",
    "K_e",
    "K_t",
    "J_m",
    "B_v",
    "gear_ratio",
    "pulley_r",
    "k_t",
    "c_t",
    "mu_sh",
    "v_strib",
    "tau_st_sh",
    "J_j",
    "m",
    "L_c",
    "g",
    "k_s",
    "tau_pre",
    "theta_s0",
    "theta_eq",
    "b_j",
    "tau_cj",
    "k_env",
    "c_env",
    "theta_contact",
    "com_angle",
    "hx_rate",
    "enc_m_counts",
    "enc_j_bits",
    "delay_steps",
}


def _is_finite_number(value: Any) -> bool:
    """判断值是否为有限的整数或浮点数。"""

    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _require_non_empty_string(document: Mapping[str, Any], key: str, errors: list[str]) -> None:
    value = document.get(key)
    if not isinstance(value, str) or not value.strip():
        errors.append(f"{key} 必须是非空字符串")


def validate_parameters(document: Mapping[str, Any]) -> list[str]:
    """校验参数文档并返回错误列表。"""

    errors: list[str] = []
    if not isinstance(document, Mapping):
        return ["参数文档必须是对象"]
    _require_non_empty_string(document, "schema_version", errors)
    _require_non_empty_string(document, "param_version", errors)
    for group in ("controller", "plant"):
        if not isinstance(document.get(group), Mapping):
            errors.append(f"{group} 必须是对象")
    plant = document.get("plant")
    if isinstance(plant, Mapping):
        missing = sorted(REQUIRED_PLANT_FIELDS - set(plant))
        errors.extend(f"plant 缺少字段 {name}" for name in missing)
        for name, value in plant.items():
            if name.startswith("_"):
                continue
            if not _is_finite_number(value) and not isinstance(value, bool):
                errors.append(f"plant.{name} 必须是有限数值或布尔值")
    return errors


def validate_scenario(document: Mapping[str, Any]) -> list[str]:
    """校验场景文档并返回错误列表。"""

    errors: list[str] = []
    if not isinstance(document, Mapping):
        return ["场景文档必须是对象"]
    _require_non_empty_string(document, "scenario_version", errors)
    if not isinstance(document.get("simulation_only"), bool):
        errors.append("simulation_only 必须是布尔值")
    dt = document.get("dt")
    if not _is_finite_number(dt) or dt <= 0.0:
        errors.append("dt 必须是正的有限数值")
    duration_steps = document.get("duration_steps")
    if not isinstance(duration_steps, int) or isinstance(duration_steps, bool) or duration_steps <= 0:
        errors.append("duration_steps 必须是正整数")
    excitation = document.get("excitation")
    if not isinstance(excitation, Mapping):
        errors.append("excitation 必须是对象")
    else:
        if excitation.get("type") not in {"step", "ramp", "sine", "sweep"}:
            errors.append("excitation.type 不是支持的激励类型")
        if not isinstance(excitation.get("enable"), bool):
            errors.append("excitation.enable 必须是布尔值")
        for field in ("t0_steps", "amplitude"):
            if field in excitation and not _is_finite_number(excitation[field]):
                errors.append(f"excitation.{field} 必须是有限数值")
        if isinstance(excitation.get("t0_steps"), (int, float)) and excitation["t0_steps"] < 0:
            errors.append("excitation.t0_steps 不能为负数")
    if not isinstance(document.get("disturbances"), list):
        errors.append("disturbances 必须是数组")
    if not isinstance(document.get("overrides"), Mapping):
        errors.append("overrides 必须是对象")
    if document.get("simulation_only") is False:
        license_name = document.get("bench_license")
        if not isinstance(license_name, str) or not license_name.strip():
            errors.append("非仿真场景必须提供非空 bench_license")
    return errors


def load_json(path: Path) -> Mapping[str, Any]:
    """读取 JSON 对象。"""

    with path.open("r", encoding="utf-8") as stream:
        value = json.load(stream)
    if not isinstance(value, Mapping):
        raise ValueError(f"{path} 顶层必须是对象")
    return value


def main() -> int:
    parser = argparse.ArgumentParser(description="校验 i.MX6ULL 参数和场景")
    parser.add_argument("params", type=Path)
    parser.add_argument("scenario", type=Path)
    args = parser.parse_args()
    errors = [f"参数: {error}" for error in validate_parameters(load_json(args.params))]
    errors.extend(f"场景: {error}" for error in validate_scenario(load_json(args.scenario)))
    if errors:
        print("输入校验失败")
        for error in errors:
            print(f"- {error}")
        return 2
    print("输入校验通过")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
