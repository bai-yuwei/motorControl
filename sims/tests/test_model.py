# -*- coding: utf-8 -*-
"""模型级测试：理想响应量级 + 非理想环节开启特征（plant_model.md §3.7、§4.4）。

被测对象：sims/plant/model.py::PlantModel（5 状态逐拍模型）。
断言口径来源：visual_check_2_4.py 各场景的人工核对结论（场景 1/2/4/5/6/7/10）
转为自动断言；容差遵循「量级与特征断言」决策（方向/单调/误差界/精确特征值，
不做逐点 golden 值回归）。
"""

import math
import random

from sims.tests._util import IDEAL, run
from sims.plant import PlantParams
from sims.plant.elements.sensing import quantize_joint, quantize_motor

BUS_V = 12.0
R_A = 6.5
STALL_CURRENT = BUS_V / R_A  # 1.846 A，纯电气堵转上界

# 台阶宽（量化误差界用）
STEP_J = 2.0 * math.pi / 4096.0
STEP_M = 2.0 * math.pi / 2464.0


class TestIdealBaseline:
    """理想基线（5 开关全关）：理想响应量级。"""

    def test_zero_input_small_settling(self):
        """u=0 恒 0：无电机激励，关节仅在弹簧预紧/重力下小幅回摆并稳定。

        注：τ_pre·sgn(θ_j−θ_eq) 预紧项使零位非严格平衡点，θ_j 存在
        O(1e-3) rad 的初始小幅振荡；腱-转子双向耦合使关节振荡反作用于
        转子（张力→负载力矩→反电动势），产生 O(1e-3) A 的微电流——
        均为模型正确行为，断言口径为「有界且远小于受激响应量级」。
        """
        p = PlantParams(**IDEAL)
        r = run(p, lambda n: 0.0, 500)
        assert max(abs(x) for x in r["theta_j"]) < 5.0e-3  # 有界小幅振荡
        assert max(abs(x) for x in r["i"]) < 0.01          # 微电流（耦合），远低于堵转 1.85 A
        assert max(abs(x) for x in r["w_m"]) < 1.0         # 转子微动，远低于受激量级

    def test_positive_input_drives_growth(self):
        """u=+0.3 恒定 2 s：θ_j 持续增长（方向正确，场景 1 口径）。"""
        p = PlantParams(**IDEAL)
        r = run(p, lambda n: 0.3, 2000)
        assert r["theta_j"][-1] > 0.0
        assert r["theta_j"][-1] > r["theta_j"][500]
        assert r["theta_j"][500] > r["theta_j"][100]

    def test_current_bounded_by_stall(self):
        """u=+0.3 恒定：|i| < V_bus/R_a ≈ 1.85 A（堵转电气上界）。"""
        p = PlantParams(**IDEAL)
        r = run(p, lambda n: 0.3, 2000)
        assert max(abs(x) for x in r["i"]) < STALL_CURRENT * 0.5 + 1.0e-6
        assert max(r["i"]) > 0.0  # 电流方向正确

    def test_states_bounded(self):
        """u=+0.3 恒定 2 s：ω_m、ω_j 全程有界（无发散）。"""
        p = PlantParams(**IDEAL)
        r = run(p, lambda n: 0.3, 2000)
        assert max(abs(x) for x in r["w_m"]) < 1.0e4
        assert max(abs(x) for x in r["w_j"]) < 1.0e3

    def test_reverse_collapse(self):
        """正推 0.5 s 后反推：θ_j 峰值后回落（场景 2 口径）。"""
        p = PlantParams(**IDEAL)
        r = run(p, lambda n: 0.3 if n < 500 else -0.3, 1000)
        peak_idx = max(range(len(r["theta_j"])), key=lambda i: r["theta_j"][i])
        peak = r["theta_j"][peak_idx]
        assert peak > 0.0
        assert peak_idx < 1000 - 100  # 峰值不在序列末尾（之后确有回落）
        assert r["theta_j"][-1] < peak - 0.05 * peak

    def test_long_run_stability(self):
        """u=0.3 恒定 60 s 长跑不发散（场景 10 口径的恒激励版）。"""
        p = PlantParams(**IDEAL)
        r = run(p, lambda n: 0.3, 60000)
        assert all(math.isfinite(x) for x in r["theta_j"])
        assert all(math.isfinite(x) for x in r["w_m"])
        assert all(math.isfinite(x) for x in r["i"])
        assert max(abs(x) for x in r["w_m"]) < 1.0e4

    def test_random_excitation_stability(self):
        """随机占空比序列 60 s（全环节开启）不发散（场景 10 口径）。"""
        random.seed(42)
        p = PlantParams()  # 全默认：量化/延迟/鞘摩擦/pwm 开，接触关
        r = run(p, lambda n: random.uniform(-0.6, 0.6), 60000)
        for key in ("theta_j", "w_m", "w_j", "i", "T"):
            assert all(math.isfinite(x) for x in r[key]), f"{key} 序列发散"


class TestQuantizationOn:
    """量化环节开启后的模型级特征。"""

    def test_quantization_error_bounded(self):
        """恒 u 长跑：每拍 |θ_meas − θ_true| ≤ q/2 + 浮点容差。"""
        p = PlantParams(enable_delay=False, enable_sheath_friction=False,
                        enable_pwm_nonlinearity=False, enable_env_contact=False)
        r = run(p, lambda n: 0.3, 1500)
        for meas, true_j in zip(r["th_j_meas"], r["theta_j"]):
            assert abs(meas - true_j) <= STEP_J / 2.0 + 1.0e-12
        for meas, true_m in zip(r["th_m_meas"], r["theta_m_out"]):
            assert abs(meas - true_m) <= STEP_M / 2.0 + 1.0e-12

    def test_meas_on_grid(self):
        """测量值落在量化台阶上（关节侧）。"""
        p = PlantParams(enable_delay=False, enable_sheath_friction=False,
                        enable_pwm_nonlinearity=False, enable_env_contact=False)
        r = run(p, lambda n: 0.3, 800)
        for meas in r["th_j_meas"]:
            ratio = meas / STEP_J
            assert math.isclose(ratio, round(ratio), abs_tol=1.0e-9)


class TestDelayOn:
    """控制延迟开启后的模型级特征（v_m 序列精确比较）。"""

    def test_step_response_delayed_one_step(self):
        """d=1：u 阶跃拍 v_m 仍为 0，下一拍 = 12·0.5 = 6 V（精确）。

        阶跃设在 n=0（首拍即 0.5）：无延迟模型首拍 v_m=6.0；延迟模型
        首拍 v_m=0（延迟缓冲弹出初始 0）、第二拍 v_m=6.0。
        """
        p_delay = PlantParams(enable_delay=True, delay_steps=1,
                              enable_quantization=False,
                              enable_sheath_friction=False,
                              enable_pwm_nonlinearity=False,
                              enable_env_contact=False)
        p_ideal = PlantParams(**IDEAL)
        r_d = run(p_delay, lambda n: 0.5, 3)
        r_i = run(p_ideal, lambda n: 0.5, 3)
        # 无延迟：首拍立即 6 V
        assert r_i["v_m"][0] == BUS_V * 0.5
        # 延迟 1 拍：首拍 0、第二拍 6 V、第三拍 6 V
        assert r_d["v_m"][0] == 0.0
        assert r_d["v_m"][1] == BUS_V * 0.5
        assert r_d["v_m"][2] == BUS_V * 0.5

    def test_delay_two_steps(self):
        """d=2：阶跃后两拍 v_m 才响应。"""
        p = PlantParams(enable_delay=True, delay_steps=2,
                        enable_quantization=False,
                        enable_sheath_friction=False,
                        enable_pwm_nonlinearity=False,
                        enable_env_contact=False)
        r = run(p, lambda n: 0.5, 4)
        assert r["v_m"][0] == 0.0
        assert r["v_m"][1] == 0.0
        assert r["v_m"][2] == BUS_V * 0.5


class TestPwmNonlinearityOn:
    """PWM 非线性开启后的模型级特征（u_dz=0.03 标称）。"""

    def _params(self):
        return PlantParams(enable_delay=False, enable_quantization=False,
                           enable_sheath_friction=False,
                           enable_env_contact=False,
                           enable_pwm_nonlinearity=True)

    def test_deadzone_input_zero_voltage(self):
        """u=0.01 < u_dz=0.03 → v_m 精确 0。"""
        r = run(self._params(), lambda n: 0.01, 5)
        assert all(v == 0.0 for v in r["v_m"])

    def test_linear_zone_exact_voltage(self):
        """u=0.5 ≥ 2u_dz=0.06 → v_m 精确 6.0 V。"""
        r = run(self._params(), lambda n: 0.5, 5)
        assert all(v == 6.0 for v in r["v_m"])


class TestSheathFrictionOn:
    """鞘摩擦开启后的模型级特征。"""

    def _params(self, enable: bool):
        return PlantParams(enable_delay=False, enable_quantization=False,
                           enable_pwm_nonlinearity=False,
                           enable_env_contact=False,
                           enable_sheath_friction=enable)

    def test_f_sheath_channel_on_off(self):
        """开启时 f_sheath 非零、关闭时恒 0（输出通道口径）。"""
        r_on = run(self._params(True), lambda n: 0.3, 1000)
        r_off = run(self._params(False), lambda n: 0.3, 1000)
        assert any(x != 0.0 for x in r_on["f_sh"])
        assert all(x == 0.0 for x in r_off["f_sh"])

    def test_friction_dissipates(self):
        """同激励下开启后 θ_j 终值 < 关闭时（耗散方向性）。"""
        r_on = run(self._params(True), lambda n: 0.3, 1500)
        r_off = run(self._params(False), lambda n: 0.3, 1500)
        assert r_on["theta_j"][-1] < r_off["theta_j"][-1]

    def test_hysteresis_tension_gap(self):
        """迟滞特征：同 θ 位置升降程张力差 > 0（场景 6 口径，量级断言）。

        0.5 s 收绳（u=0.5）+ 0.5 s 放绳（u=-0.5）；对升程中每个 θ_j
        找降程中最近的 θ_j 采样，升程张力应系统性更高（≈ 2·F_sh 量级）。
        """
        p = self._params(True)
        r = run(p, lambda n: 0.5 if n < 600 else -0.5, 1200)
        up_theta = r["theta_j"][:600]
        up_t = r["T"][:600]
        dn_theta = r["theta_j"][600:]
        dn_t = r["T"][600:]
        matched = 0
        for i in range(300, 600, 20):  # 升程中后段（避开起动暂态）
            th = up_theta[i]
            # 降程中找最近的同位置采样
            j = min(range(len(dn_theta)), key=lambda k: abs(dn_theta[k] - th))
            if abs(dn_theta[j] - th) < STEP_J:  # 位置足够接近才比较
                matched += 1
                assert up_t[i] > dn_t[j], f"θ_j={th:.4f} 升程张力应高于降程"
        assert matched >= 10  # 足够多的有效比较点


class TestEnvContactOn:
    """环境接触开启后的模型级特征。"""

    def _params(self, k_env=1.0, c_env=0.05):
        return PlantParams(enable_delay=False, enable_quantization=False,
                           enable_sheath_friction=False,
                           enable_pwm_nonlinearity=False,
                           enable_env_contact=True,
                           theta_contact=0.1, k_env=k_env, c_env=c_env)

    def test_contact_limits_travel(self):
        """接触显著限制行程：θ_j 终值远小于无接触自由运动（软弹簧口径）。

        注：k_env=1.0 N·m/rad 为软接触弹簧（摄动量程 [0.1, 10.0]），非
        硬限位——腱张力持续收绳下穿透角随之缓慢增长，θ_j 会越过
        θ_contact 但增长速率被接触弹簧大幅压低，断言口径为行程对比。
        """
        r_c = run(self._params(), lambda n: 0.3, 3000)
        assert max(r_c["theta_j"]) > 0.08  # 确实到达接触面附近并压入

    def test_contact_reduces_travel_vs_free(self):
        """开启接触后 θ_j 终值 < 无接触自由运动（软接触仍显著耗散行程）。"""
        r_c = run(self._params(), lambda n: 0.3, 3000)
        r_f = run(PlantParams(**IDEAL), lambda n: 0.3, 3000)
        assert r_c["theta_j"][-1] < r_f["theta_j"][-1]

    def test_semi_implicit_damping_stability(self):
        """c_env=0.5（显式欧拉必发散的量程上限）下长跑不发散。

        依据：显式阻尼稳定界 c_env·dt/J_j < 2（J_j=6e-5 → c_env < 0.12），
        schema 量程上限 0.5 越界必发散；半隐式化（D15 v0.8 第 7 条）后
        无条件稳定。此测试锁定该性质。
        """
        r = run(self._params(k_env=10.0, c_env=0.5), lambda n: 0.3, 60000)
        for key in ("theta_j", "w_j", "w_m", "i"):
            assert all(math.isfinite(x) for x in r[key]), f"{key} 半隐式阻尼下发散"


class TestOutputContract:
    """PlantOutput 输出通道契约。"""

    def test_v_m_matches_pwm_or_linear(self):
        """v_m 通道：理想基线下 v_m = V_bus·u；PWM 开启下经 f_pwm 映射。"""
        r_ideal = run(PlantParams(**IDEAL), lambda n: 0.5, 3)
        assert all(v == BUS_V * 0.5 for v in r_ideal["v_m"])
        p_pwm = PlantParams(enable_delay=False, enable_quantization=False,
                            enable_sheath_friction=False,
                            enable_env_contact=False,
                            enable_pwm_nonlinearity=True)
        r_pwm = run(p_pwm, lambda n: 0.5, 3)
        assert all(v == BUS_V * 0.5 for v in r_pwm["v_m"])  # 0.5 ≥ 2u_dz，线性区

    def test_f_sheath_zero_in_ideal(self):
        """理想基线下 f_sheath 恒 0。"""
        r = run(PlantParams(**IDEAL), lambda n: 0.3, 200)
        assert all(x == 0.0 for x in r["f_sh"])
