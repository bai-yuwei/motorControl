# -*- coding: utf-8 -*-
"""功率级低占空比非线性映射 f_pwm（plant_model.md §3.1）。"""

import math


def pwm_map(u: float, u_dz: float) -> float:
    """归一化占空比 → 归一化电压映射（软化死区，C1 连续、单调、奇对称）。

    u    : 归一化占空比，[-1, +1]
    u_dz : 等效死区半宽（无量纲），|u| < u_dz 区增益渐降为 0
    返回 : 归一化电枢电压系数，[-1, +1]；乘 V_bus 得实际电压

    分段（a = |u|）：
      a ≤ u_dz        → 0（死区）
      u_dz < a < 2u_dz → f = a·S((a-u_dz)/u_dz)，S 为 0→1 平滑 S 曲线
      a ≥ 2u_dz       → u（线性区）
    两端导数均为 0（S 曲线端点性质），C1 衔接；过渡区内 df/da = S + a·S'/u_dz
    ≥ 0，严格单调无下凹。小幅值区输出受静摩擦/电流过零区钳制（等效增益
    下降），线性区增益 1。芯片级 250 ns 死区不建模（§3.1 说明）。
    """
    if u_dz <= 0.0:
        return u
    a = abs(u)
    if a <= u_dz:
        return 0.0
    if a >= 2.0 * u_dz:
        return u
    s = (a - u_dz) / u_dz             # ∈ (0, 1)
    smooth = s * s * (3.0 - 2.0 * s)  # S 曲线：端点导数 0
    return math.copysign(a * smooth, u)
