# -*- coding: utf-8 -*-
"""摩擦环节纯函数（plant_model.md §3.4 鞘摩擦、§3.5 关节轴承摩擦）。

鞘摩擦为无内部状态的非线性环节（D15），stick-slip 微观振荡不在复现目标内，
速度死区化处理见 _sgn_soft 注释。
"""

import math

# 死区化符号函数的速度阈值：鞘摩擦用 m/s（比正常绳速低两个量级），
# 关节摩擦用 rad/s（比正常角速度低两个量级）。按 D15「stick-slip 不在
# 复现目标内」的口径，死区内摩擦力线性收敛到 0，防 sgn 过零抖动。
_V_TH_SHEATH = 1.0e-4  # m/s
_V_TH_JOINT = 1.0e-3   # rad/s


def _sgn_soft(v: float, v_th: float) -> float:
    """死区化符号函数：|v| < v_th 时线性收敛到 0，其余 ±1。

    相比硬 sgn：过零处无跳变，数值稳定；牺牲 stick 段的精确
    静平衡（无状态模型的固有限度，D15 已论证不在复现目标内）。
    """
    if abs(v) < v_th:
        return v / v_th
    return math.copysign(1.0, v)


def sheath_friction(
    delta_dot: float,
    tension: float,
    mu_sh: float,
    v_strib: float,
    tau_st_sh: float,
) -> float:
    """鞘摩擦折算到腱绳的等效轴向阻力 F_sheath（N）。

    delta_dot  : 腱伸长速率 δ̇ = d(x_m - x_j)/dt，m/s
    tension    : 腱张力 T，N（鞘摩擦随张力标度，T=0 时为 0，即 w(T)）
    mu_sh      : 鞘库仑摩擦系数（库仑主项 τ_c^sh = mu_sh·T，随张力线性标度）
    v_strib    : Stribeck 速度，m/s
    tau_st_sh  : 鞘静摩擦幅值，N

    返回 F_sheath（N），**与 δ̇ 同号**（阻碍相对滑动的阻力口径，D15 v0.8
    符号修正）：收绳（δ̇>0）时 F_sheath>0，加大电机负载 τ_load=r(T+F_sheath)；
    放绳（δ̇<0）时反向。
    方程（plant_model.md §3.4，T≥0 恒成立故 sgn(T)·w(T) 项实现为 w(T)）：
      F_sheath = +[τ_c^sh·sgn(δ̇) + (τ_st^sh - τ_c^sh)·exp(-|δ̇|/v_s)·sgn(δ̇)]·w(T)
    sgn(δ̇) 以 _sgn_soft 替代；静摩擦项为起动附加分量，随速度指数衰减，
    仅在 (τ_st^sh > τ_c^sh) 时为正，否则截为 0（静摩擦不低于库仑）。
    """
    if tension <= 0.0:
        return 0.0
    tau_c = mu_sh * tension
    stribeck = (tau_st_sh - tau_c) * math.exp(-abs(delta_dot) / v_strib)
    if stribeck < 0.0:
        stribeck = 0.0
    sgn = _sgn_soft(delta_dot, _V_TH_SHEATH)
    magnitude = tau_c * sgn + stribeck * sgn
    return magnitude


def joint_friction(w_j: float, b_j: float, tau_cj: float) -> float:
    """关节轴承摩擦力矩 τ_fr,j（N·m，与 ω_j 反号的耗散力矩）。

    w_j   : 关节角速度，rad/s
    b_j   : 粘性摩擦系数，N·m·s/rad
    tau_cj: 库仑摩擦力矩，N·m

    返回耗散力矩，调用方以减号入关节方程（plant_model.md §3.5）。
    """
    return b_j * w_j + tau_cj * _sgn_soft(w_j, _V_TH_JOINT)
