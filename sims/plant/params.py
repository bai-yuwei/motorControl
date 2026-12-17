# -*- coding: utf-8 -*-
"""plant 参数数据类（对应 docs/sim/plant_model.md §4.2 权威 schema）。

字段命名、单位、标称值与 schema 表一一对应；来源标注（手册值/⑨辨识/H3 实测/摄动）
见 plant_model.md §4.2，此处不重复。schema_version/param_version 顶层字段由
sims/params/ 权威 JSON（子任务 2.5）承载，本类只管 plant 组。
"""

from dataclasses import dataclass, fields, MISSING
import json
from pathlib import Path

# 控制拍长（D1，固定）：速度环 1 kHz
DT: float = 1.0e-3


@dataclass
class PlantParams:
    """被控对象参数集（单位在字段注释中标注，SI 单位制）。

    全部字段带标称默认值（plant_model.md §4.2 标称列），构造时可直接
    覆盖任意字段；from_dict 提供按名构造与未知键校验，供 2.5 参数 JSON
    加载对接。
    """

    # --- 功率级 ---
    bus_voltage: float = 12.0          # V，母线电压
    u_dz: float = 0.03                 # 无量纲，低占空比非线性等效死区（⑨辨识）

    # --- 电机电气 ---
    R_a: float = 6.5                   # Ω，电枢电阻
    L_a: float = 1.2e-3                # H，电枢电感
    K_e: float = 0.031                 # V·s/rad，反电动势系数
    K_t: float = 0.031                 # N·m/A，力矩系数（电机轴侧）

    # --- 电机转子 ---
    J_m: float = 1.0e-5                # kg·m²，转子+减速箱折算惯量（电机轴侧）
    B_v: float = 1.0e-5                # N·m·s/rad，转子粘性摩擦系数

    # --- 传动 ---
    gear_ratio: float = 56.0           # 减速比 1:56（转子侧→输出侧）
    pulley_r: float = 0.0062            # m，绳轮半径
    k_t: float = 5.0e4                 # N/m，腱等效刚度
    c_t: float = 20.0                  # N·s/m，腱等效阻尼

    # --- 鞘摩擦 ---
    mu_sh: float = 0.15                # 无量纲，鞘库仑摩擦系数（随张力线性标度）
    v_strib: float = 0.01              # m/s，Stribeck 速度
    tau_st_sh: float = 0.5             # N，鞘静摩擦幅值

    # --- 关节（摆杆 + 弹簧 + 轴承）---
    J_j: float = 6.0e-5                # kg·m²，关节侧折算惯量
    m: float = 0.018                    # kg，摆杆质量
    L_c: float = 0.03584                  # m，摆杆质心距关节轴
    g: float = 9.81                    # m/s²，重力加速度
    k_s: float = 0.3                   # N·m/rad，回程弹簧刚度
    tau_pre: float = 0.02              # N·m，弹簧预紧等效力矩
    theta_s0: float = 0.0              # rad，弹簧自由位对应关节角
    theta_eq: float = 0.0              # rad，预紧方向翻转的平衡角
    b_j: float = 1.0e-4                # N·m·s/rad，关节轴承粘性摩擦系数
    tau_cj: float = 2.0e-3             # N·m，关节轴承库仑摩擦力矩

    # --- 环境接触（摄动参数，默认关闭）---
    k_env: float = 1.0                 # N·m/rad，环境接触刚度
    c_env: float = 0.05                # N·m·s/rad，环境接触阻尼
    theta_contact: float = 0.7585835284944017         # rad，接触面对应关节角

    # v0.18: COM offset from upright, nominally 18 g from CAD mass distribution
    com_angle: float = 0.09412
    hx_rate: int = 80

    # --- 感知链 ---
    enc_m_counts: float = 2464.0       # counts/转，电机侧输出轴四倍频计数
    enc_j_bits: int = 12               # bit，AS5600 分辨率
    delay_steps: int = 1               # 拍，控制延迟（{1, 2}，⑧实测回填）

    # --- 非理想环节开关（全部关闭 = 理想基线，plant_model.md §4.4）---
    enable_quantization: bool = True    # 双编码器量化
    enable_delay: bool = True           # 控制延迟
    enable_sheath_friction: bool = True  # 鞘摩擦
    enable_pwm_nonlinearity: bool = True  # 低占空比非线性
    enable_env_contact: bool = False    # 环境接触（默认关：空载基线，接触场景由 scenario 启用）

    def __post_init__(self) -> None:
        # 量程与合法性校验（schema §4.2 量程列的硬下/上限，防参数配置笔误静默发散）
        checks = (
            (self.hx_rate in (10,80), "HX711 采样率仅支持 10/80 SPS"),
            (self.L_a > 0.0, "L_a 必须为正"),
            (self.R_a > 0.0, "R_a 必须为正"),
            (self.J_m > 0.0, "J_m 必须为正"),
            (self.J_j > 0.0, "J_j 必须为正"),
            (self.k_t > 0.0, "k_t 必须为正"),
            (self.k_s >= 0.0, "k_s 不得为负"),
            (self.pulley_r > 0.0, "pulley_r 必须为正"),
            (self.gear_ratio > 0.0, "gear_ratio 必须为正"),
            (self.enc_m_counts > 0.0, "enc_m_counts 必须为正"),
            (self.enc_j_bits in (8, 9, 10, 11, 12, 13, 14, 15, 16), "enc_j_bits 须为 8–16 整数"),
            (self.delay_steps in (1, 2), "delay_steps 仅支持 {1, 2}（plant_model.md §3.6）"),
            (0.0 <= self.u_dz <= 0.5, "u_dz 须在 [0, 0.5]"),
            (self.mu_sh >= 0.0, "mu_sh 不得为负"),
            (self.v_strib > 0.0, "v_strib 必须为正"),
            (self.tau_st_sh >= 0.0, "tau_st_sh 不得为负"),
            (self.k_env >= 0.0 and self.c_env >= 0.0, "k_env/c_env 不得为负"),
        )
        for ok, msg in checks:
            if not ok:
                raise ValueError(f"PlantParams 校验失败: {msg}")

    @classmethod
    def from_dict(cls, data: dict) -> "PlantParams":
        """按名构造 PlantParams；未知键抛错，防 schema 笔误静默丢失。

        data 为 plant 组字典（不含 schema_version 等顶层字段）。
        """
        known = {f.name for f in fields(cls)}
        unknown = set(data) - known
        if unknown:
            raise KeyError(f"未知 plant 参数字段: {sorted(unknown)}；权威 schema 见 plant_model.md §4.2")
        return cls(**data)


def load_plant_params(path: str | Path) -> PlantParams:
    """读取权威参数文件（sims/params/params.json，D5/D17），返回 PlantParams。

    校验顶层 schema_version/param_version 必填且 schema_version 匹配当前
    加载器支持的版本（"1.0"）；plant 组经 PlantParams.from_dict 按名构造
    （未知键抛错，防 schema 笔误静默丢失）。controller 组为占位（任务④
    回填）、场景以独立场景文件表达（sims/params/scenarios/*.json，D17），
    本加载器均不处理。
    """
    path = Path(path)
    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    for key in ("schema_version", "param_version"):
        if key not in data:
            raise KeyError(f"参数文件缺少顶层必填字段 {key}（D5）：{path}")
    if data["schema_version"] != "1.0":
        raise ValueError(
            f"schema_version 不支持: {data['schema_version']!r}（当前加载器支持 '1.0'）：{path}"
        )
    if not isinstance(data.get("plant"), dict):
        raise TypeError(f"参数文件缺少 plant 组或其类型非字典：{path}")
    return PlantParams.from_dict(data["plant"])
