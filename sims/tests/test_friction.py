# -*- coding: utf-8 -*-
"""摩擦环节特征测试（plant_model.md §3.4 鞘摩擦、§3.5 关节轴承摩擦）。

被测对象：sims/plant/elements/friction.py 的 sheath_friction / joint_friction
（无状态纯函数）。断言口径：张力门控、方向口径（阻力与 δ̇ 同号）、
库仑+Stribeck 特征、静摩擦截 0 分支、粘性+库仑软化特征。
"""

import math

from sims.plant.elements.friction import joint_friction, sheath_friction

# 标称参数（PlantParams 默认值口径）
MU_SH = 0.15
V_STRIB = 0.01
TAU_ST_SH = 0.5
B_J = 1.0e-4
TAU_CJ = 2.0e-3

_V_TH_SHEATH = 1.0e-4  # friction.py 内部死区阈值（与实现一致，勿改）


class TestSheathFriction:
    """鞘摩擦 F_sheath（N，轴向阻力口径）。"""

    def test_relaxed_tendon_zero(self):
        """T ≤ 0 → 精确 0（松弛侧无鞘摩擦）。"""
        for t in (0.0, -1.0):
            assert sheath_friction(0.01, t, MU_SH, V_STRIB, TAU_ST_SH) == 0.0

    def test_zero_speed_zero(self):
        """δ̇ = 0 → 0（软化 sgn 在零点收敛，无跳变）。"""
        assert sheath_friction(0.0, 5.0, MU_SH, V_STRIB, TAU_ST_SH) == 0.0

    def test_sign_follows_velocity(self):
        """F_sheath 与 δ̇ 同号（阻力口径，D15 v0.8）：收绳为正、放绳为负。"""
        for v in (0.01, -0.01, 0.1, -0.1):
            f = sheath_friction(v, 5.0, MU_SH, V_STRIB, TAU_ST_SH)
            assert math.copysign(1.0, f) == math.copysign(1.0, v), f"δ̇={v} 方向不符"

    def test_high_speed_coulomb_limit(self):
        """大速度（|δ̇| ≫ v_strib）→ F ≈ μ_sh·T（Stribeck 项指数衰减为 0）。"""
        t = 5.0
        v = 0.5  # 50 倍 Stribeck 速度，exp(-50) ≈ 2e-22
        f = sheath_friction(v, t, MU_SH, V_STRIB, TAU_ST_SH)
        assert math.isclose(f, MU_SH * t, rel_tol=1.0e-9)

    def test_low_speed_static_boost(self):
        """低速（|δ̇| ≪ v_strib）→ |F| > μ_sh·T（静摩擦附加分量增强）。

        静摩擦增益仅在 τ_st^sh > τ_c = μ_sh·T 时出现（否则截 0，见下一
        测试），故此处取 T=1.0 N（τ_c=0.15 < τ_st=0.5）。
        """
        t = 1.0
        tau_c = MU_SH * t  # 0.15 N
        for v in (_V_TH_SHEATH, 5.0e-4, 1.0e-3):
            f = sheath_friction(v, t, MU_SH, V_STRIB, TAU_ST_SH)
            assert abs(f) > tau_c, f"|δ̇|={v} 应高于纯库仑主项（静摩擦增益）"

    def test_stribeck_decay_monotonic(self):
        """Stribeck 衰减：固定方向，|F| 随 |δ̇| 增大单调下降趋于库仑主项。"""
        t = 5.0
        tau_c = MU_SH * t
        speeds = [5.0e-4, 1.0e-3, 2.0e-3, 5.0e-3, 1.0e-2, 2.0e-2, 1.0e-1]
        prev = None
        for v in speeds:
            f = sheath_friction(v, t, MU_SH, V_STRIB, TAU_ST_SH)
            excess = f - tau_c  # 静摩擦附加分量
            if prev is not None:
                assert excess <= prev, f"|δ̇|={v} 附加分量未单调衰减"
            prev = excess

    def test_static_term_clamped_when_below_coulomb(self):
        """静摩擦项为负（τ_st < τ_c）时截 0：F 仍与 δ̇ 同号且不低于库仑口径。

        τ_st^sh=0.1 < τ_c=μ·T=0.75 → 原始 Stribeck 项为负，实现截 0 后
        F = τ_c·sgn(δ̇)，即低速同方向时 |F| ≥ τ_c·(软化 sgn 值)。
        """
        t = 5.0
        tau_c = MU_SH * t
        v = 1.0e-3  # 死区外（软化 sgn = 1），远小于 v_strib
        f = sheath_friction(v, t, MU_SH, V_STRIB, 0.1)
        assert math.isclose(f, tau_c, rel_tol=1.0e-12)

    def test_tension_scaling(self):
        """库仑主项随张力线性标度：T 翻倍 → 大速度 F 翻倍。"""
        v = 0.5
        f1 = sheath_friction(v, 2.0, MU_SH, V_STRIB, TAU_ST_SH)
        f2 = sheath_friction(v, 4.0, MU_SH, V_STRIB, TAU_ST_SH)
        assert math.isclose(f2, 2.0 * f1, rel_tol=1.0e-9)


class TestJointFriction:
    """关节轴承摩擦 τ_fr,j（N·m，耗散力矩，调用方以减号入方程）。"""

    def test_pure_viscous(self):
        """tau_cj = 0 → 输出精确 = b_j·w_j（纯粘性）。"""
        for w in (0.5, -0.5, 10.0):
            assert joint_friction(w, B_J, 0.0) == B_J * w

    def test_zero_speed_zero(self):
        """w_j = 0 → 0（软化 sgn 零点收敛，无过零跳变）。"""
        assert joint_friction(0.0, B_J, TAU_CJ) == 0.0

    def test_high_speed_coulomb_limit(self):
        """大速度 → τ ≈ b_j·w_j + tau_cj·sgn(w_j)。"""
        w = 5.0  # 远大于 _V_TH_JOINT=1e-3
        expected = B_J * w + TAU_CJ
        assert math.isclose(joint_friction(w, B_J, TAU_CJ), expected, rel_tol=1.0e-12)
        assert math.isclose(joint_friction(-w, B_J, TAU_CJ), -expected, rel_tol=1.0e-12)

    def test_odd_symmetry(self):
        """奇对称：τ(-w) = -τ(w)。"""
        for i in range(-50, 51):
            w = i / 50.0
            assert joint_friction(-w, B_J, TAU_CJ) == -joint_friction(w, B_J, TAU_CJ)

    def test_soft_sgn_linear_zone(self):
        """死区内 |w| < v_th：软化 sgn 线性插值，τ 随 w 连续（无跳变）。"""
        v_th = 1.0e-3
        w = 5.0e-4  # 死区内
        expected = B_J * w + TAU_CJ * (w / v_th)
        assert math.isclose(joint_friction(w, B_J, TAU_CJ), expected, rel_tol=1.0e-12)
