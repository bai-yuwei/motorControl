# -*- coding: utf-8 -*-
"""感知链环节：双编码器量化 + 控制延迟（plant_model.md §3.6）。

延迟缓冲（有状态）由 PlantModel 持有，本模块只含量化纯函数与
延迟缓冲辅助类。
"""

import math

_TWO_PI = 2.0 * math.pi


def quantize(angle: float, counts_per_rev: float) -> float:
    """角度编码器量化（round 到最近计数台阶）。

    angle          : 真实角度，rad
    counts_per_rev : 每转计数（电机侧 2464、关节侧 4096）
    返回           : 量化后角度，rad，台阶宽 2π/counts_per_rev
    """
    step = _TWO_PI / counts_per_rev
    return round(angle / step) * step


def quantize_motor(theta_m_output: float, enc_m_counts: float) -> float:
    """电机侧编码器量化（θ_m_output 为输出轴角 θ_m/N，rad）。

    台阶 2π/2464 ≈ 0.146°/count（霍尔 11 PPR × 1:56 × 四倍频）。
    """
    return quantize(theta_m_output, enc_m_counts)


def quantize_joint(theta_j: float, enc_j_bits: int) -> float:
    """关节侧 AS5600 量化（rad）。

    12 bit → 4096 步/转，台阶 2π/4096 ≈ 0.0879°/步（绝对式）。
    """
    counts_per_rev = float(1 << enc_j_bits)
    return quantize(theta_j, counts_per_rev)


class DelayBuffer:
    """控制输入延迟缓冲：u_m^n = u^(n-d)（plant_model.md §3.6）。

    d ∈ {1, 2} 拍（⑧实测回填）；enable_delay 关闭时 PlantModel 直接
    旁路，不经过本类。
    """

    def __init__(self, steps: int) -> None:
        if steps not in (1, 2):
            raise ValueError(f"delay_steps 仅支持 {{1, 2}}，收到 {steps}")
        self._steps = steps
        # 初始填 0：上电首拍起控制器尚未输出，对象视角输入为 0
        self._hist: list[float] = [0.0] * steps

    def push_pop(self, u: float) -> float:
        """推入当前拍 u，弹出延迟 d 拍前的旧值。"""
        oldest = self._hist.pop(0)
        self._hist.append(u)
        return oldest
