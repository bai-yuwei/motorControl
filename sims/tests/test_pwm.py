# -*- coding: utf-8 -*-
"""功率级映射 f_pwm 环节特征测试（plant_model.md §3.1）。

被测对象：sims/plant/elements/pwm.py::pwm_map（无状态纯函数）。
断言口径：死区/线性区精确分段、过渡区特征、C1 连续性与单调性、奇对称。
"""

import math

import pytest

from sims.plant.elements.pwm import pwm_map

U_DZ = 0.03  # 标称死区半宽


class TestPwmMapDeadZone:
    """死区与线性区精确分段。"""

    def test_dead_zone_zero(self):
        """|u| ≤ u_dz → 输出精确 0（含边界点）。"""
        for u in (0.0, 0.01, 0.02, U_DZ, -U_DZ, -0.02):
            assert pwm_map(u, U_DZ) == 0.0, f"u={u} 应在死区内输出 0"

    def test_linear_zone_identity(self):
        """|u| ≥ 2·u_dz → 输出精确等于 u（线性区增益 1）。"""
        for u in (2.0 * U_DZ, 0.1, 0.5, 1.0, -2.0 * U_DZ, -0.5, -1.0):
            assert pwm_map(u, U_DZ) == u, f"u={u} 应在线性区恒等输出"

    def test_transition_zone_sign_and_range(self):
        """过渡区 u_dz < |u| < 2u_dz：输出与 u 同号，介于 0 与 u 之间。"""
        for u in (0.04, 0.05, 0.055, -0.04, -0.055):
            f = pwm_map(u, U_DZ)
            assert math.copysign(1.0, f) == math.copysign(1.0, u), f"u={u} 输出应同号"
            assert 0.0 < abs(f) < abs(u), f"u={u} 过渡区幅值应介于 0 与 |u| 之间"


class TestPwmMapContinuity:
    """连续性、单调性与奇对称。"""

    def test_monotonic(self):
        """单调不减：沿 u 扫描输出不下降。"""
        prev = pwm_map(-1.0, U_DZ)
        for i in range(1, 1001):
            u = -1.0 + 2.0 * i / 1000.0
            cur = pwm_map(u, U_DZ)
            assert cur >= prev, f"u={u:.4f} 处输出下降：{prev} -> {cur}"
            prev = cur

    def test_boundary_continuity(self):
        """死区边界与线性区边界连续：两侧极限点函数值一致。

        离散边界点本身分段归属已由精确断言覆盖（u_dz 归死区、2u_dz 归
        线性区）；此处核对边界点与过渡区近旁点输出之差随步长收敛到 0
        量级（无跳变），即 C0 连续。
        """
        eps = 1.0e-9
        # 死区边界：边界值 0，过渡区近旁点幅值 ~ O(eps)（S 曲线端点导数 0，实际更小）
        assert pwm_map(U_DZ + eps, U_DZ) < 1.0e-6
        assert pwm_map(-(U_DZ + eps), U_DZ) > -1.0e-6
        # 线性区边界：边界值 u，过渡区近旁点与 u 之差 ~ O(eps)
        assert math.isclose(pwm_map(2.0 * U_DZ - eps, U_DZ), 2.0 * U_DZ, abs_tol=1.0e-6)
        assert math.isclose(pwm_map(-(2.0 * U_DZ - eps), U_DZ), -2.0 * U_DZ, abs_tol=1.0e-6)

    def test_odd_symmetry(self):
        """奇对称：f(-u) = -f(u)。"""
        for i in range(-100, 101):
            u = i / 100.0
            assert pwm_map(-u, U_DZ) == -pwm_map(u, U_DZ), f"u={u} 不满足奇对称"


class TestPwmMapDegenerate:
    """退化参数。"""

    def test_zero_deadzone_identity(self):
        """u_dz = 0 → 恒等映射（pwm.py L22-23 口径）。"""
        for i in range(-100, 101):
            u = i / 100.0
            assert pwm_map(u, 0.0) == u

    def test_negative_deadzone_identity(self):
        """u_dz < 0 → 恒等映射（非法输入旁路口径）。"""
        assert pwm_map(0.2, -0.01) == 0.2

    @pytest.mark.parametrize("u_dz", [0.0, U_DZ, 0.5])
    def test_output_within_unit_range(self, u_dz):
        """输出恒在 [-1, +1]（归一化电压系数契约）。"""
        for i in range(-100, 101):
            u = i / 100.0
            assert -1.0 <= pwm_map(u, u_dz) <= 1.0
