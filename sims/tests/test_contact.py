# -*- coding: utf-8 -*-
"""环境接触环节特征测试（plant_model.md §3.5 环境接触项、§4.3 摄动参数）。

被测对象：sims/plant/elements/contact.py::env_contact_torque（无状态纯函数，
显式公式）。注：model.py 内联接触逻辑对阻尼做了半隐式化（D15 v0.8 第 7 条），
环节函数本身保持显式公式，本文件按显式公式断言；半隐式行为由 test_model.py
覆盖。
"""

import math

K_ENV = 1.0    # N·m/rad（标称，摄动量程 [0.1, 10.0]）
C_ENV = 0.05   # N·m·s/rad（标称，摄动量程 [0.0, 0.5]）
THETA_CONTACT = 0.5  # rad


class TestEnvContactTorque:
    """环境接触力矩 τ_env（N·m，反力矩口径）。"""

    def test_no_contact_zero(self):
        """pen ≤ 0（θ_j ≤ θ_contact，含边界）→ 精确 0。"""
        for theta in (0.0, 0.3, THETA_CONTACT, -1.0):
            assert env_check(theta) == 0.0

    def test_contact_stiffness_term(self):
        """pen > 0、w_j = 0 → 精确 k_env·pen（纯弹簧项）。"""
        for theta in (THETA_CONTACT + 1.0e-3, 0.6, 1.0):
            pen = theta - THETA_CONTACT
            tau = _tau(theta, 0.0)
            assert math.isclose(tau, K_ENV * pen, rel_tol=1.0e-15)

    def test_linear_superposition_exact(self):
        """线性叠加精确：固定 pen 扫描 w_j，差分 τ(w2) − τ(w1) = c_env·(w2 − w1)。"""
        theta = 0.8  # pen = 0.3
        ws = [-2.0, -0.5, 0.0, 0.5, 2.0]
        taus = [_tau(theta, w) for w in ws]
        for i in range(len(ws) - 1):
            diff = taus[i + 1] - taus[i]
            expected = C_ENV * (ws[i + 1] - ws[i])
            assert math.isclose(diff, expected, rel_tol=1.0e-12), \
                f"w={ws[i]}→{ws[i+1]} 差分不符"

    def test_damping_direction(self):
        """阻尼项与速度同号叠加：w_j > 0 增大力矩、w_j < 0 减小（相对 w_j=0 基准）。"""
        theta = 0.8
        base = _tau(theta, 0.0)
        assert _tau(theta, 1.0) > base
        assert _tau(theta, -1.0) < base

    def test_no_contact_ignores_velocity(self):
        """无穿透时速度再大也返回 0。"""
        assert _tau(THETA_CONTACT - 0.1, 10.0) == 0.0

    def test_contact_face_value_zero(self):
        """θ_j 恰在接触面 → 0（仅穿透才产生力矩）。"""
        assert _tau(THETA_CONTACT, 0.0) == 0.0


def _tau(theta_j: float, w_j: float) -> float:
    """带标称参数的便捷调用（非测试用例，仅供内部取值）。"""
    from sims.plant.elements.contact import env_contact_torque
    return env_contact_torque(theta_j, w_j, THETA_CONTACT, K_ENV, C_ENV)


def env_check(theta_j: float) -> float:
    """无接触判定的便捷包装。"""
    return _tau(theta_j, 0.0)
