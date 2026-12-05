# -*- coding: utf-8 -*-
"""环境接触环节（plant_model.md §3.5 环境接触项）。"""


def env_contact_torque(
    theta_j: float, w_j: float, theta_contact: float, k_env: float, c_env: float
) -> float:
    """环境接触力矩 τ_env（N·m，作用在关节上的反力矩）。

    theta_j       : 关节角，rad
    w_j           : 关节角速度，rad/s
    theta_contact : 接触面对应关节角，rad（θ_j 超过即产生穿透）
    k_env         : 环境接触刚度，N·m/rad（摄动参数，量程 [0.1, 10.0]）
    c_env         : 环境接触阻尼，N·m·s/rad（摄动参数，量程 [0.0, 0.5]）

    返回 τ_env（N·m）：θ_pen = θ_j - theta_contact 为穿透角，仅在
    θ_j > theta_contact 时非零；无接触时返回 0。调用方以减号入关节
    方程（力矩方向阻碍侵入）。
    """
    pen = theta_j - theta_contact
    if pen <= 0.0:
        return 0.0
    return k_env * pen + c_env * w_j
