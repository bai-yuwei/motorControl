# -*- coding: utf-8 -*-
"""2.6 单元测试共享工具：逐拍推进记录与理想基线参数。

照搬自 sims/host/visual_check_2_4.py 的 run/IDEAL（L30-61）。照搬而非
import 的理由：该脚本为顶层脚本，import 即触发绘图与 print 副作用，会
污染测试输出。

供 test_model.py 等模型级测试复用；环节级测试（elements/ 纯函数）直接
传标量参数，不经本模块。
"""

from sims.plant import DT, PlantModel, PlantParams

# 非理想环节 5 开关全关 = 理想基线（plant_model.md §4.4）
IDEAL = dict(
    enable_quantization=False,
    enable_delay=False,
    enable_sheath_friction=False,
    enable_pwm_nonlinearity=False,
    enable_env_contact=False,
)


def run(params: PlantParams, u_seq, n: int) -> dict[str, list[float]]:
    """逐拍推进 n 拍，返回各真值/测量序列（键与 visual_check_2_4 一致）。

    u_seq : lambda n: ...，按拍号返回归一化占空比 u ∈ [-1, +1]
    """
    m = PlantModel(params)
    rec: dict[str, list[float]] = {k: [] for k in (
        "t", "theta_m_out", "w_m", "i", "theta_j", "w_j",
        "T", "f_sh", "v_m", "th_m_meas", "th_j_meas",
    )}
    for n_i in range(n):
        u = u_seq(n_i)
        o = m.step(u)
        rec["t"].append((n_i + 1) * DT)
        rec["theta_m_out"].append(o.theta_m / params.gear_ratio)
        rec["w_m"].append(o.w_m)
        rec["i"].append(o.i)
        rec["theta_j"].append(o.theta_j)
        rec["w_j"].append(o.w_j)
        rec["T"].append(o.tension)
        rec["f_sh"].append(o.f_sheath)
        rec["v_m"].append(o.v_m)
        rec["th_m_meas"].append(o.theta_m_meas)
        rec["th_j_meas"].append(o.theta_j_meas)
    return rec
