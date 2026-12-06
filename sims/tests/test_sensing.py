# -*- coding: utf-8 -*-
"""感知链环节特征测试（plant_model.md §3.6）。

被测对象：sims/plant/elements/sensing.py 的量化纯函数
（quantize / quantize_motor / quantize_joint）与 DelayBuffer（有状态辅助类）。
断言口径：量化台阶倍数、误差界 [-q/2, q/2]、同台阶稳定性、台阶宽精确值、
延迟精确序列（纯缓冲区搬移，无浮点运算，可 == 比较）。
"""

import math

import pytest

from sims.plant.elements.sensing import DelayBuffer, quantize, quantize_joint, quantize_motor

ENC_M_COUNTS = 2464.0   # 电机侧输出轴四倍频计数（霍尔 11 PPR × 1:56 × 4）
ENC_J_BITS = 12         # AS5600 分辨率
STEP_M = 2.0 * math.pi / ENC_M_COUNTS   # ≈ 0.00255 rad（0.146°/count）
STEP_J = 2.0 * math.pi / float(1 << ENC_J_BITS)  # ≈ 0.001534 rad（0.0879°/步）


class TestQuantize:
    """量化纯函数特征。"""

    def test_result_on_grid(self):
        """量化值是台阶宽 q 的整数倍（浮点意义下）。"""
        q = STEP_J
        for i in range(-200, 201):
            angle = i * q * 0.37
            meas = quantize(angle, float(1 << ENC_J_BITS))
            assert math.isclose(meas / q, round(meas / q), abs_tol=1.0e-9), f"angle={angle} 未落在台阶上"

    def test_error_bounded_half_step(self):
        """量化误差 ∈ [-q/2, q/2]。"""
        q = STEP_M
        import random
        random.seed(7)
        for _ in range(500):
            angle = random.uniform(-50.0, 50.0)
            meas = quantize(angle, ENC_M_COUNTS)
            err = meas - angle
            assert -q / 2.0 - 1.0e-12 <= err <= q / 2.0 + 1.0e-12, \
                f"angle={angle} 误差 {err} 超出 ±q/2"

    def test_rounds_to_nearest(self):
        """最近舍入：真值恰在台阶上时精确还原；偏离半步内归最近台阶。"""
        q = STEP_J
        assert quantize(10.0 * q, float(1 << ENC_J_BITS)) == 10.0 * q  # 台阶上精确还原
        assert quantize(10.0 * q + 0.4 * q, float(1 << ENC_J_BITS)) == 10.0 * q  # 同台阶内归同点

    def test_same_step_stability(self):
        """同一台阶内两点量化值相同。"""
        q = STEP_M
        base = 7.3 * q
        assert quantize(base + 0.3 * q, ENC_M_COUNTS) == quantize(base + 0.49 * q, ENC_M_COUNTS)

    def test_cross_step_boundary(self):
        """跨台阶边界跳一步：+q 之外进入下一台阶。"""
        q = STEP_M
        lo = quantize(1.5 * q, ENC_M_COUNTS)
        hi = quantize(1.5 * q + 1.05 * q, ENC_M_COUNTS)
        assert math.isclose(hi - lo, q, rel_tol=1.0e-12)

    def test_step_width_motor(self):
        """电机侧台阶宽精确值：2π/2464 ≈ 0.146°/count（§3.6 口径）。"""
        assert math.isclose(STEP_M, 2.0 * math.pi / 2464.0, rel_tol=1.0e-15)
        assert math.isclose(math.degrees(STEP_M), 0.146, abs_tol=5.0e-4)

    def test_step_width_joint_12bit(self):
        """关节侧 12 bit 台阶宽精确值：2π/4096 ≈ 0.0879°/步。

        相邻台阶两点量化值之差恰为 ±q（方向取决于舍入落点，取绝对值）。
        """
        q = 2.0 * math.pi / 4096.0
        delta = abs(quantize_joint(0.05, ENC_J_BITS) - quantize_joint(0.05 + q, ENC_J_BITS))
        assert math.isclose(math.degrees(delta), math.degrees(q), abs_tol=1.0e-9)
        assert math.isclose(math.degrees(q), 0.0879, abs_tol=5.0e-4)

    def test_quantize_motor_delegates(self):
        """quantize_motor 与 quantize(angle, enc_m_counts) 等价。"""
        angle = 1.234567
        assert quantize_motor(angle, ENC_M_COUNTS) == quantize(angle, ENC_M_COUNTS)

    def test_quantize_joint_uses_bit_width(self):
        """quantize_joint 以 2^bits 为每转计数。"""
        angle = 0.6789
        assert quantize_joint(angle, ENC_J_BITS) == quantize(angle, float(1 << ENC_J_BITS))
        # 8 bit 与 12 bit 台阶宽不同（8 bit 更粗）
        q8 = 2.0 * math.pi / 256.0
        assert quantize_joint(angle, 8) != quantize_joint(angle, ENC_J_BITS)
        assert math.isclose(quantize_joint(angle, 8) / q8, round(quantize_joint(angle, 8) / q8), abs_tol=1.0e-9)


class TestDelayBuffer:
    """控制延迟缓冲（u_m^n = u^(n-d)）。"""

    def test_invalid_steps_raises(self):
        """steps ∉ {1, 2} → ValueError。"""
        for bad in (0, 3, -1):
            with pytest.raises(ValueError):
                DelayBuffer(bad)

    def test_initial_zero(self):
        """初始填 0：上电首拍 push_pop 返回 0（对象视角输入为 0）。"""
        assert DelayBuffer(1).push_pop(5.0) == 0.0
        assert DelayBuffer(2).push_pop(5.0) == 0.0

    def test_delay_one_exact_sequence(self):
        """d=1：序列 [a, b, c] → 输出 [0, a, b]（纯搬移，精确 ==）。"""
        buf = DelayBuffer(1)
        out = [buf.push_pop(x) for x in (1.5, -2.5, 3.75)]
        assert out == [0.0, 1.5, -2.5]

    def test_delay_two_exact_sequence(self):
        """d=2：序列 [a, b, c] → 输出 [0, 0, a]。"""
        buf = DelayBuffer(2)
        out = [buf.push_pop(x) for x in (1.5, -2.5, 3.75)]
        assert out == [0.0, 0.0, 1.5]

    def test_state_advance(self):
        """长序列推进：d=2 时第 n 拍输出 = 第 n-2 拍输入。"""
        buf = DelayBuffer(2)
        seq = [i * 0.1 - 1.0 for i in range(20)]
        out = [buf.push_pop(x) for x in seq]
        for n in range(2, 20):
            assert out[n] == seq[n - 2]
