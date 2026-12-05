# -*- coding: utf-8 -*-
"""2.4 对象模型可视化检查脚本（诊断产物落 sims/results/，D16，git 忽略不入库）。

按 smoke 的 10 类场景生成诊断图，供人工核对模型行为：
    python sims/host/visual_check_2_4.py
输出：sims/results/visual_check_2_4/*.png
"""

import math
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")  # 无窗口环境直接出图
import matplotlib.pyplot as plt

# 保证 sims 包可导入（脚本位于 sims/host/，仓库根为其父目录的父目录）
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from sims.plant import PlantModel, PlantParams, DT

OUT_DIR = ROOT / "sims" / "results" / "visual_check_2_4"
OUT_DIR.mkdir(parents=True, exist_ok=True)

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "sans-serif"]
plt.rcParams["axes.unicode_minus"] = False


def run(params, u_seq, n):
    """跑一段仿真，返回时间轴与各真值/测量序列。"""
    m = PlantModel(params)
    rec = {k: [] for k in ("t", "theta_m_out", "w_m", "i", "theta_j", "w_j",
                           "T", "f_sh", "v_m", "th_m_meas", "th_j_meas")}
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


def save(fig, name):
    path = OUT_DIR / name
    fig.savefig(path, dpi=130, bbox_inches="tight")
    plt.close(fig)
    print(f"  -> {path.relative_to(ROOT)}")


IDEAL = dict(enable_quantization=False, enable_delay=False,
             enable_sheath_friction=False, enable_pwm_nonlinearity=False,
             enable_env_contact=False)

print("场景 1：理想基线恒定 u=0.3（2 s）")
p1 = PlantParams(**IDEAL)
r1 = run(p1, lambda n: 0.3, 2000)
fig, ax = plt.subplots(2, 2, figsize=(11, 7))
fig.suptitle("理想基线：u=0.3 恒定（恒压持续收绳，θ_j 持续增长属物理正确）")
ax[0, 0].plot(r1["t"], r1["theta_j"]); ax[0, 0].set_title("关节角 θ_j (rad)")
ax[0, 1].plot(r1["t"], r1["i"]); ax[0, 1].set_title("电枢电流 i (A)")
ax[1, 0].plot(r1["t"], r1["w_m"]); ax[1, 0].set_title("转子角速度 ω_m (rad/s)")
ax[1, 1].plot(r1["t"], r1["T"]); ax[1, 1].set_title("腱张力 T (N)")
for a in ax.flat:
    a.set_xlabel("t (s)"); a.grid(True)
fig.tight_layout()
save(fig, "1_ideal_baseline.png")

print("场景 2：反向驱动回落（0.5 s 正推 + 0.5 s 反推）")
p2 = PlantParams(**IDEAL)
r2 = run(p2, lambda n: 0.3 if n < 500 else -0.3, 1000)
fig, ax = plt.subplots(2, 1, figsize=(10, 6), sharex=True)
fig.suptitle("反向驱动：θ_j 峰值后回落")
ax[0].plot(r2["t"], r2["theta_j"]); ax[0].set_ylabel("θ_j (rad)")
ax[1].plot(r2["t"], r2["w_j"]); ax[1].set_ylabel("ω_j (rad/s)")
ax[1].set_xlabel("t (s)")
for a in ax: a.grid(True)
ax[0].axvline(0.5, color="r", ls="--", alpha=0.5, label="换向 u=0.3→-0.3")
ax[0].legend()
fig.tight_layout()
save(fig, "2_reverse.png")

print("场景 3：量化误差锯齿（量化点-真值偏差）")
p3 = PlantParams(enable_delay=False, enable_sheath_friction=False,
                 enable_pwm_nonlinearity=False, enable_env_contact=False)
r3 = run(p3, lambda n: 0.3, 1500)
step_j = 2 * math.pi / 4096
step_m = 2 * math.pi / 2464
fig, ax = plt.subplots(2, 1, figsize=(11, 6), sharex=True)
fig.suptitle("感知量化误差（量化值-真值）：均匀锯齿 = 台阶效应正确")
err_j = [(a - b) / step_j for a, b in zip(r3["th_j_meas"], r3["theta_j"])]
err_m = [(a - b) / step_m for a, b in zip(r3["th_m_meas"], r3["theta_m_out"])]
ax[0].plot(r3["t"], err_j, lw=0.5)
ax[0].set_ylabel("误差 / 台阶宽")
ax[0].set_title(f"关节侧 AS5600（台阶 {math.degrees(step_j):.4f}°）；范围应 ∈ (-0.5, 0.5]")
ax[1].plot(r3["t"], err_m, lw=0.5, color="tab:orange")
ax[1].set_ylabel("误差 / 台阶宽")
ax[1].set_title(f"电机侧霍尔四倍频（台阶 {math.degrees(step_m):.4f}°）")
ax[1].set_xlabel("t (s)")
for a in ax:
    a.grid(True); a.set_ylim(-0.6, 0.6)
fig.tight_layout()
save(fig, "3_quantization.png")

print("场景 4：控制延迟一拍")
p4 = PlantParams(enable_delay=True, enable_quantization=False,
                 enable_sheath_friction=False, enable_pwm_nonlinearity=False,
                 enable_env_contact=False, delay_steps=1)
p4b = PlantParams(**IDEAL)
r4 = run(p4, lambda n: 0.5 if n >= 200 else 0.0, 400)
r4b = run(p4b, lambda n: 0.5 if n >= 200 else 0.0, 400)
fig, ax = plt.subplots(figsize=(10, 4))
fig.suptitle("控制延迟 d=1：电压阶跃滞后一拍（红线延迟 vs 蓝线无延迟）")
ax.plot(r4b["t"], r4b["v_m"], label="无延迟")
ax.plot(r4["t"], r4["v_m"], drawstyle="steps-post", label="延迟 1 拍")
ax.set_xlabel("t (s)"); ax.set_ylabel("V_m (V)"); ax.legend(); ax.grid(True)
fig.tight_layout()
save(fig, "4_delay.png")

print("场景 5：f_pwm 低占空比非线性")
from sims.plant.elements.pwm import pwm_map
u_axis = [i / 500 for i in range(-500, 501)]
fig, ax = plt.subplots(figsize=(8, 5))
fig.suptitle("f_pwm 低占空比非线性映射（u_dz=0.03，带小死区软饱和）")
ax.plot(u_axis, [pwm_map(u, 0.03) for u in u_axis])
ax.plot(u_axis, u_axis, "k--", alpha=0.4, label="线性理想")
ax.set_xlabel("u（归一化占空比）"); ax.set_ylabel("f_pwm(u)")
ax.legend(); ax.grid(True)
fig.tight_layout()
save(fig, "5_pwm_map.png")

print("场景 6：鞘摩擦速度特性与迟滞回线")
from sims.plant.elements.friction import sheath_friction
fig, ax = plt.subplots(1, 2, figsize=(11, 4.5))
fig.suptitle("鞘摩擦：速度特性（左）；慢三角波往复张力-位移迟滞回线（右）")
v_axis = [i * 1e-4 for i in range(-60, 61)]
ax[0].semilogx([abs(v) if v != 0 else 1e-6 for v in v_axis],
               [sheath_friction(v, 5.0, 0.15, 0.01, 0.5) for v in v_axis])
ax[0].set_xlabel("|δ̇| (m/s, 对数轴)"); ax[0].set_ylabel("F_sheath (N), T=5 N")
ax[0].set_title("库仑+Stribeck+静摩擦（死区软化可见）"); ax[0].grid(True, which="both")
# 迟滞回线：一升一降
p6 = PlantParams(enable_delay=False, enable_quantization=False,
                 enable_sheath_friction=True, enable_pwm_nonlinearity=False,
                 enable_env_contact=False)
r6 = run(p6, lambda n: 0.5 if n < 600 else -0.5, 1200)
up_x, up_T = r6["theta_j"][:600], r6["T"][:600]
dn_x, dn_T = r6["theta_j"][600:], r6["T"][600:]
ax[1].plot(up_x, up_T, label="升程（收绳）")
ax[1].plot(dn_x, dn_T, label="降程（放绳）")
ax[1].set_xlabel("θ_j (rad)"); ax[1].set_ylabel("T (N)")
ax[1].set_title("升降程张力差 ≈ 2·F_sh（迟滞环）"); ax[1].legend(); ax[1].grid(True)
fig.tight_layout()
save(fig, "6_sheath_friction.png")

print("场景 7：环境接触（k_env 三档）")
fig, ax = plt.subplots(figsize=(10, 5))
fig.suptitle("环境接触：不同 k_env 下 θ_j 被接触面（0.1 rad）限位")
for k, c, sty in ((0.5, 0.1, "-"), (2.0, 0.1, "--"), (10.0, 0.1, ":")):
    p7 = PlantParams(enable_delay=False, enable_quantization=False,
                     enable_sheath_friction=False, enable_pwm_nonlinearity=False,
                     enable_env_contact=True, theta_contact=0.1, k_env=k, c_env=c)
    r7 = run(p7, lambda n: 0.3, 3000)
    ax.plot(r7["t"], r7["theta_j"], sty, label=f"k_env={k}, c_env={c}")
p7b = PlantParams(**IDEAL)
r7b = run(p7b, lambda n: 0.3, 3000)
ax.plot(r7b["t"], r7b["theta_j"], color="k", alpha=0.4, label="无接触")
ax.axhline(0.1, color="r", ls="--", alpha=0.5, label="接触面 θ_contact=0.1")
ax.set_xlabel("t (s)"); ax.set_ylabel("θ_j (rad)"); ax.legend(); ax.grid(True)
fig.tight_layout()
save(fig, "7_contact.png")

print("场景 8：电流方程数值稳定性（L_a 量程下限）")
p8 = PlantParams(L_a=0.5e-3, **{k: v for k, v in IDEAL.items()})
r8 = run(p8, lambda n: 0.5, 2000)
fig, ax = plt.subplots(figsize=(10, 4))
fig.suptitle("电流稳定性：L_a=0.5e-3（量程下限，隐式欧拉）——首拍放大")
ax.plot(r8["t"], r8["i"])
ax.set_xlim(0, 0.02)  # 前 20 ms：一阶建立过程
ax.set_xlabel("t (s)"); ax.set_ylabel("i (A)")
ax.axhline(12 * 0.5 / 6.5, color="r", ls="--", alpha=0.6, label="堵转稳态 0.923 A")
ax.legend(); ax.grid(True)
fig.tight_layout()
save(fig, "8_current_stability.png")

print("场景 9：全非理想环节开启的综合闭环（阶跃响应）")
p9 = PlantParams()  # 默认：量化/延迟/鞘摩擦/pwm 开，接触关
r9a = run(p9, lambda n: 0.3 if n >= 200 else 0.0, 1200)
p9b = PlantParams(**IDEAL)
r9b = run(p9b, lambda n: 0.3 if n >= 200 else 0.0, 1200)
fig, ax = plt.subplots(2, 1, figsize=(10, 7), sharex=True)
fig.suptitle("综合对比：全非理想环节开启（红）vs 理想基线（蓝）——u 阶跃 0→0.3")
ax[0].plot(r9b["t"], r9b["theta_j"], label="理想基线")
ax[0].plot(r9a["t"], r9a["theta_j"], label="全环节开启")
ax[0].set_ylabel("θ_j (rad)"); ax[0].legend(); ax[0].grid(True)
ax[1].plot(r9b["t"], r9b["T"], label="理想基线")
ax[1].plot(r9a["t"], r9a["T"], label="全环节开启")
ax[1].set_ylabel("T (N)"); ax[1].set_xlabel("t (s)"); ax[1].legend(); ax[1].grid(True)
fig.tight_layout()
save(fig, "9_full_compare.png")

print("场景 10：随机占空比序列长程稳定性（60 s）")
import random
random.seed(42)
p10 = PlantParams()  # 全默认（含量化/延迟/鞘摩擦/pwm）
r10 = run(p10, lambda n: random.uniform(-0.6, 0.6), 60000)
fig, ax = plt.subplots(3, 1, figsize=(11, 8), sharex=True)
fig.suptitle("长程稳定性：u∈[-0.6,0.6] 随机序列 60 s（全环节开启）")
ax[0].plot(r10["t"], r10["theta_j"]); ax[0].set_ylabel("θ_j (rad)")
ax[1].plot(r10["t"], r10["i"]); ax[1].set_ylabel("i (A)")
ax[2].plot(r10["t"], r10["w_m"]); ax[2].set_ylabel("ω_m (rad/s)")
ax[2].set_xlabel("t (s)")
for a in ax: a.grid(True)
fig.tight_layout()
save(fig, "10_long_run.png")

print(f"\n全部图已输出至 {OUT_DIR}")
