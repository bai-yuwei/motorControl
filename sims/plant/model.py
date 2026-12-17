# -*- coding: utf-8 -*-
"""被控对象逐拍仿真模型（plant_model.md §3 方程的 Python 落地）。

口径：逐拍推进 dt=1e-3 s（D1）、模型内部 double（D4）、非理想环节全部
可独立开关（§4.4，全关 = 理想基线）。数值积分：电流方程隐式欧拉 +
机械方程半隐式欧拉（§3.7，D15 v0.8 定稿）。

模块边界（D10）：本包只实现被控对象，不含任何控制律；宿主（sims/host/）
负责调用本模型与算法核心。
"""

import math
from dataclasses import dataclass

from .rig import transmission, contact_arm, E5_FACTOR, LIMITS
from .params import DT, PlantParams
from .elements.friction import joint_friction, sheath_friction
from .elements.pwm import pwm_map
from .elements.sensing import DelayBuffer, quantize_joint, quantize_motor


@dataclass
class PlantOutput:
    """单拍输出：真值（D7 记录与步骤⑨辨识对照用）+ 量化测量值。

    单位：角度 rad、角速度 rad/s、电流 A、力矩 N·m、张力 N。
    """

    # --- 真值（模型内部状态，double）---
    theta_m: float   # 转子角（电机轴侧），rad
    w_m: float       # 转子角速度，rad/s
    i: float         # 电枢电流，A
    theta_j: float   # 关节角，rad
    w_j: float       # 关节角速度，rad/s
    tension: float   # 腱张力 T，N
    tau_load: float  # 腱经绳轮反作用于输出轴的力矩 r·(T + F_sheath)，N·m
    f_sheath: float  # 鞘摩擦等效轴向阻力，N（关闭时为 0）
    v_m: float       # 本拍电枢端电压，V（经 f_pwm 映射后）

    # --- 感知链输出（量化后测量值）---
    theta_m_meas: float  # 电机侧编码器测量（输出轴角），rad
    theta_j_meas: float  # 关节侧 AS5600 测量，rad

    input_tension: float
    contact_force: float
    e5_vertical: float | None
    e6_vertical: float | None
    at_stop: bool  # true if any substep hit either mechanical stop


class PlantModel:
    """直流减速电机腱鞘传动关节的逐拍被控对象模型。

    用法：
        model = PlantModel(PlantParams())
        out = model.step(u)   # u ∈ [-1,+1] 归一化占空比（D2），每拍调用一次

    状态全部保存在实例内（与 D3 纪律同构）；5 个状态：θ_m、ω_m、i、
    θ_j、ω_j（D15 v0.8，鞘摩擦无内部状态）。
    """

    def __init__(self, params: PlantParams) -> None:
        self.p = params
        self._sample_phase = 0
        # --- 初始状态：全部静止于零位（θ_j=0 杆身竖直向上）---
        self.theta_m = 0.0       # rad，电机轴侧
        self.w_m = 0.0           # rad/s
        self.i = 0.0             # A
        self.theta_j = 0.0       # rad
        self.w_j = 0.0           # rad/s
        # 延迟缓冲（enable_delay 关闭时旁路）
        self._delay = DelayBuffer(params.delay_steps) if params.enable_delay else None

    # ------------------------------------------------------------------
    # 内部：腱张力与鞘摩擦（§3.4）
    # ------------------------------------------------------------------
    def _tension_and_sheath(self) -> tuple[float, float, float]:
        """计算腱张力 T、鞘摩擦 F_sheath、负载力矩 τ_load。

        返回 (T, F_sheath, tau_load)，单位 N / N / N·m。
        """
        p = self.p
        x_m = p.pulley_r * self.theta_m / p.gear_ratio
        x_j, radius = transmission(self.theta_j)
        delta = x_m - x_j
        cable_speed = p.pulley_r * self.w_m / p.gear_ratio
        delta_dot = cable_speed - radius * self.w_j
        # 腱张力：T = max(k_t·δ + c_t·δ̇, 0)，单向约束「只拉不推」
        tension = max(p.k_t * delta + p.c_t * delta_dot, 0.0)
        if p.enable_sheath_friction:
            f_sh = sheath_friction(cable_speed, tension, p.mu_sh, p.v_strib, p.tau_st_sh)
        else:
            f_sh = 0.0
        f_sh = max(f_sh, -tension)
        tau_load = p.pulley_r * (tension + f_sh)
        return tension, f_sh, tau_load

    # ------------------------------------------------------------------
    # 内部：关节力矩装配（§3.5）
    # ------------------------------------------------------------------
    def _joint_torque(self, tension: float, w_j: float) -> tuple[float, float]:
        """装配关节侧力矩（N·m）：腱 + 弹簧 + 重力 - 轴承摩擦 - 接触弹簧。

        J_j·dω_j/dt = L_arm·T + τ_s + τ_g - τ_fr,j - τ_env
        返回 (F0, c_env_active)：F0 为除接触阻尼外的力矩代数和，
        c_env_active 为接触阻尼系数（无接触时 0，供半隐式阻尼积分）。
        """
        p = self.p
        tau_tendon = transmission(self.theta_j)[1] * tension
        # 回程弹簧（完整公式口径，2.4 用户拍板）：
        # τ_s = -k_s·(θ_j - θ_s0) - τ_pre·sgn(θ_j - θ_eq)
        tau_spring = -p.k_s * (self.theta_j - p.theta_s0) - p.tau_pre * math.copysign(
            1.0, self.theta_j - p.theta_eq
        )
        # 杆向上，重力使正偏角增大
        tau_grav = p.m * p.g * p.L_c * math.sin(self.theta_j+p.com_angle)
        tau_fric = joint_friction(w_j, p.b_j, p.tau_cj)
        if p.enable_env_contact and self.theta_j > p.theta_contact:
            # 接触弹簧 + 阻尼；阻尼项单独返回（见下，半隐式处理防数值发散）
            pen = self.theta_j - p.theta_contact
            F0 = (
                tau_tendon + tau_spring + tau_grav - tau_fric - p.k_env * pen
            )
            return F0, p.c_env
        return (
            tau_tendon + tau_spring + tau_grav - tau_fric,
            0.0,
        )

    # ------------------------------------------------------------------
    # 逐拍推进
    # ------------------------------------------------------------------
    def step(self, u: float) -> PlantOutput:
        """推进一拍（dt = 1e-3 s），返回本拍末状态与感知输出。

        u : 归一化占空比 ∈ [-1,+1]（D2）；越界截断（宿主侧应保证饱和）。
        """
        p = self.p
        if u > 1.0:
            u = 1.0
        elif u < -1.0:
            u = -1.0

        # --- 1) 控制延迟：u_m^n = u^(n-d)（§3.6）---
        u_delayed = self._delay.push_pop(u) if self._delay is not None else u

        # --- 2) 功率级映射：V_m = V_bus·f_pwm(u)（§3.1）---
        if p.enable_pwm_nonlinearity:
            v_m = p.bus_voltage * pwm_map(u_delayed, p.u_dz)
        else:
            v_m = p.bus_voltage * u_delayed

        # 1 kHz external clock. Substeps resolve the stiff tendon near peak moment arm.
        h = DT / 10
        hit_stop = False
        for _ in range(10):
            self.i = (self.i + (v_m-p.K_e*self.w_m)*h/p.L_a)/(1+p.R_a*h/p.L_a)
            tension, f_sh, tau_load = self._tension_and_sheath()
            self.w_m += h*(p.K_t*self.i-tau_load/p.gear_ratio-p.B_v*self.w_m)/p.J_m
            self.theta_m += h*self.w_m
            f0, damping = self._joint_torque(tension,self.w_j)
            speed = (self.w_j+h*f0/p.J_j)/(1+h*damping/p.J_j)
            # Unilateral paper contact cannot pull the tip during release.
            if p.enable_env_contact and self.theta_j>p.theta_contact:
                elastic = p.k_env*(self.theta_j-p.theta_contact)
                speed = min(speed,self.w_j+h*(f0+elastic)/p.J_j)
            pos = self.theta_j+h*speed
            self.theta_j = min(LIMITS[1],max(LIMITS[0],pos))
            hit_stop |= self.theta_j in LIMITS
            self.w_j = speed if pos == self.theta_j else 0.
        tension,f_sh,tau_load = self._tension_and_sheath()
        force = 0.
        if p.enable_env_contact and self.theta_j>p.theta_contact:
            torque = p.k_env*(self.theta_j-p.theta_contact)+p.c_env*self.w_j
            force = max(0.,torque)/contact_arm(self.theta_j)
        self._sample_phase += p.hx_rate
        ready = self._sample_phase >= 1000
        self._sample_phase %= 1000

        # --- 6) 感知链量化（§3.6）---
        theta_m_output = self.theta_m / p.gear_ratio  # 输出轴角
        if p.enable_quantization:
            theta_m_meas = quantize_motor(theta_m_output, p.enc_m_counts)
            theta_j_meas = quantize_joint(self.theta_j, p.enc_j_bits)
        else:
            theta_m_meas = theta_m_output
            theta_j_meas = self.theta_j

        return PlantOutput(
            theta_m=self.theta_m,
            w_m=self.w_m,
            i=self.i,
            theta_j=self.theta_j,
            w_j=self.w_j,
            tension=tension,
            input_tension=tension+f_sh, contact_force=force,
            e5_vertical=(tension+f_sh)*E5_FACTOR if ready else None,
            e6_vertical=force if ready else None,
            at_stop=hit_stop,
            tau_load=tau_load,
            f_sheath=f_sh,
            v_m=v_m,
            theta_m_meas=theta_m_meas,
            theta_j_meas=theta_j_meas,
        )
