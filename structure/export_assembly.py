# -*- coding: utf-8 -*-
"""
dc-servo-lab 整机装配 3D 导出器（D19 v0.10）
输出：
  1) structure/drawings/assembly_preview.stl —— 全机构装配态合并 STL（θ=45° 按压位）
  2) structure/drawings/assembly_3d_iso.png / assembly_3d_side.png —— 实体着色渲染图
  3) structure/drawings/assembly_detail_wheel.png —— 刀板/压板/载物台安装特写
打印件用 structure/stl/ 真实几何按装配位摆放；电机/KP08/光轴/鞘管/扭簧/张力传感器/
轴承等标准件用简化体（示意装配关系，非采购尺寸精确模型）。

v0.10 修订（用户拍板「方案 B」：锄头状刀板 + 中空载物台 + 压板）：
  · 摆杆去圆头/去楔脚，改阶梯筋 + 托板；锄头刀板**分体**（blade.stl）2×M3 锁托板；
  · 平台柱头取消 → 载物台改**中空盒**（target_platform.stl）+ **压板**（clamp_frame.stl）；
  · 623ZZ 导轮改**独立立柱**（guide_post.stl，单侧悬臂叉耳，轮悬臂装 M3×25 轴）；
  · 张力传感器支座改**打印件**（sensor_mount.stl，底部 2×M3 盲孔 + 顶部 2×M5）；
  · 打印件 5 STL/6 件 → 9 STL/10 件。
v0.9 修订：绳轮装配位修正 (-143,-6,18.5)、底板 x[-220,80]、鞘管走线改 S 形双圆弧
  R≈29.7、腱绳去重零长度线段（此前 32 个三角面 NaN）、新增 E5 传感器组。
"""
import os, math, struct, sys
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_print_parts as P      # 几何常量单一事实源（避免两脚本漂移）

plt.rcParams['font.family'] = ['Microsoft YaHei', 'SimHei']
plt.rcParams['axes.unicode_minus'] = False

HERE = os.path.dirname(os.path.abspath(__file__))
STL = os.path.join(HERE, "stl")
OUT = os.path.join(HERE, "drawings")

THETA = 45.0          # 渲染工作位（度）——θ=45 刀板压面水平
LIGHT = np.array([0.45, -0.55, 0.70]); LIGHT = LIGHT / np.linalg.norm(LIGHT)
ROPE_Y, WHEEL_X, WHEEL_Z, WHEEL_R = P.ROPE_Y, P.WHEEL_X, P.WHEEL_Z, P.WHEEL_R
TAB_LX, TAB_LY = P.TAB_LX, P.TAB_LY
SHEATH_R = P.SHEATH_OD / 2.0      # 鞘管外半径（2×1.2 → 1.0）
MOTOR_X, MOTOR_Z = -135.0, 26.5   # 电机轴心（横放，轴沿 Y）
ARM_PRINT_SHIFT = np.array([P.HUB_D/2, 0.0, 12.0])     # 摆杆打印系平移
_, BLADE_PRINT_OFF = P.blade_to_print(P.make_blade())   # 刀板打印系平移（逆变换用）

# ---------- 基础工具 ----------
def load_stl(name):
    with open(os.path.join(STL, name), 'rb') as f:
        f.read(80); n = struct.unpack('<I', f.read(4))[0]
        raw = f.read(n * 50)
    a = np.frombuffer(raw, dtype=np.dtype([('n', '<3f4'), ('v', '<9f4'), ('attr', '<u2')]))
    return a['v'].reshape(-1, 3, 3).astype(float)

def rot_mat(rx=0, ry=0, rz=0):
    rx, ry, rz = map(math.radians, (rx, ry, rz))
    X = np.array([[1,0,0],[0,math.cos(rx),-math.sin(rx)],[0,math.sin(rx),math.cos(rx)]])
    Y = np.array([[math.cos(ry),0,math.sin(ry)],[0,1,0],[-math.sin(ry),0,math.cos(ry)]])
    Z = np.array([[math.cos(rz),-math.sin(rz),0],[math.sin(rz),math.cos(rz),0],[0,0,1]])
    return Z @ Y @ X

def xform(tris, R=None, pos=(0,0,0)):
    t = tris.copy()
    if R is not None:
        t = t @ R.T
    return t + np.array(pos)

def box_tris(x0,x1,y0,y1,z0,z1):
    c = np.array([[x0,y0,z0],[x1,y0,z0],[x1,y1,z0],[x0,y1,z0],
                  [x0,y0,z1],[x1,y0,z1],[x1,y1,z1],[x0,y1,z1]])
    faces = [(0,2,1),(0,3,2),(4,5,6),(4,6,7),(0,1,5),(0,5,4),
             (2,3,7),(2,7,6),(1,2,6),(1,6,5),(0,4,7),(0,7,3)]
    return np.array([[c[a],c[b],c[cc]] for a,b,cc in faces], dtype=float)

def tube_tris(p, q, r, seg=20):
    """p→q 圆柱面+两端盖；零长度线段退化为短柱（防除零产生 NaN 面）"""
    p, q = np.array(p, float), np.array(q, float)
    ax = q - p; L = np.linalg.norm(ax)
    if L < 1e-6:
        q = p + np.array([0.0, 0.0, max(r, 1e-3)])
        ax = q - p; L = np.linalg.norm(ax)
    ax = ax / L
    u = np.array([0,0,1.0]) if abs(ax[2]) < 0.9 else np.array([1.0,0,0])
    e1 = np.cross(ax, u); e1 /= np.linalg.norm(e1)
    e2 = np.cross(ax, e1)
    ang = np.linspace(0, 2*math.pi, seg, endpoint=False)
    ring_p = p + r*(np.outer(np.cos(ang), e1) + np.outer(np.sin(ang), e2))
    ring_q = q + r*(np.outer(np.cos(ang), e1) + np.outer(np.sin(ang), e2))
    tris = []
    for i in range(seg):
        j = (i+1) % seg
        tris += [[ring_p[i], ring_q[i], ring_q[j]], [ring_p[i], ring_q[j], ring_p[j]]]
        tris += [[p, ring_p[j], ring_p[i]]]
        tris += [[q, ring_q[i], ring_q[j]]]
    return np.array(tris, dtype=float)

def dedup(pts, eps=0.2):
    """去掉相邻过近点（此前零长度线段致 NaN 三角面）"""
    out = [tuple(np.asarray(pts[0], float))]
    for q in pts[1:]:
        q = np.asarray(q, float)
        if np.linalg.norm(q - np.array(out[-1])) > eps:
            out.append(tuple(q))
    return out

def path_tube(points, r, seg=16):
    points = dedup(points)
    return np.vstack([tube_tris(points[i], points[i+1], r, seg) for i in range(len(points)-1)])

def hex2rgb(h):
    h = h.lstrip('#')
    return tuple(int(h[i:i+2], 16)/255 for i in (0, 2, 4))

# ---------- 打印件（STL 实几何 → 装配位） ----------
def arm_tris(theta_deg):
    """摆杆：局部(lx,ly,lz)→全局(lx, −lz, ly)（Rx(+90)），再绕全局Y转 θ，轴心恒落 (0,·,75)。
       load_stl 返回 (N三角,3顶点,3坐标)，轴重排必须索引最后一轴。"""
    t = load_stl("swing_arm.stl") - ARM_PRINT_SHIFT
    t = t[..., [0, 2, 1]]          # (lx, lz, ly)
    t[..., 1] = -t[..., 1]         # (lx, −lz, ly)
    return t @ rot_mat(ry=theta_deg).T + np.array([0.0, 0.0, P.AXIS_HEIGHT])

def blade_tris(theta_deg):
    """刀板（分体件）：打印系（压面朝下贴床）→ 逆变换回局部系 → 同摆杆变换。
       打印变换 print = R2·R1·local − off（R1=rz(−45)、R2=rx(90)），
       故 local = R1⁻¹·R2⁻¹·(print + off)：先加回 off，再 rx(−90)，再 rz(+45)。"""
    t = load_stl("blade.stl") + np.array(BLADE_PRINT_OFF)
    t = t @ rot_mat(rx=-90).T
    t = t @ rot_mat(rz=45).T
    t = t[..., [0, 2, 1]]          # 局部 (lx,ly,lz) → (lx, lz, ly)
    t[..., 1] = -t[..., 1]         # → (lx, −lz, ly) 与摆杆同系
    return t @ rot_mat(ry=theta_deg).T + np.array([0.0, 0.0, P.AXIS_HEIGHT])

# 绳轮：先绕 X 转 90°（件轴 Z→全局 Y），再平移到电机轴上。
# 绕 rx=90 映射 (x,y,z)→(x,−z,y)：件 x 中心 8→全局 x、件 z 中心 4→全局 −y、
# 件 y 中心 8→全局 z。目标轴心 (−135,·,26.5)、槽中心 y=−10 → pos = (−143,−6,18.5)。
PULLEY_POS = (MOTOR_X - 8.0, -6.0, MOTOR_Z - 8.0)
PARTS = [
    ("joint_frame.stl",        None, (0, 0, 0),          "#34495e"),
    ("target_platform.stl",    None, (0, 0, 0),          "#8e44ad"),
    ("clamp_frame.stl",        None, (0, 0, P.ST_TOP),   "#9b59b6"),
    ("guide_post.stl",         None, (0, 0, 0),          "#5d6d7e"),
    ("sensor_mount.stl",       None, (0, 0, 0),          "#b9770e"),
    ("sheath_clamp.stl",       None, (-88, -18, 0),      "#16a085"),
    ("sheath_clamp.stl",       None, (-68, -18, 0),      "#148f77"),
    ("pulley.stl",             rot_mat(rx=90), PULLEY_POS, "#d35400"),
]

def build_groups():
    g = []
    # 底板（亚克力 300×200×5；布局图口径 板坐标 = 全局 + (220,100)）
    g.append(("底板 M2 亚克力 300×200×5", box_tris(-220,80,-100,100,-5,0), "#aeb6bf"))
    # 电机（横放：轴线沿 Y，平行关节轴、垂直摆动面；轴心 (x=-135, z=26.5)）
    mot = tube_tris((MOTOR_X,-63,MOTOR_Z), (MOTOR_X,-33,MOTOR_Z), 18.5, 28)
    mot = np.vstack([mot, tube_tris((MOTOR_X,-33,MOTOR_Z), (MOTOR_X,-27,MOTOR_Z), 16.0, 28)])
    mot = np.vstack([mot, tube_tris((MOTOR_X,-27,MOTOR_Z), (MOTOR_X,-5,MOTOR_Z), 3.0, 16)])
    g.append(("E1 电机 JGB37-520（横放，轴沿Y）", mot, "#2e86c1"))
    g.append(("电机 L 支架（示意）", box_tris(-160,-110,-37,-29,0,50), "#5d6d7e"))
    # KP08 ×2 + 光轴 + 磁铁 + AS5600
    kp = []
    for yy in (-31, 31):
        kp.append(box_tris(-27.5, 27.5, yy-14.5, yy+14.5, 60, 64))
        kp.append(tube_tris((0, yy-14.5, 75), (0, yy+14.5, 75), 11.5, 24))
    g.append(("KP08 轴承座 ×2（简化）", np.vstack(kp), "#7f8c8d"))
    g.append(("φ8 光轴", tube_tris((0,-46,75),(0,47,75), 4.0, 20), "#1c2833"))
    g.append(("磁铁 Ø6×2", tube_tris((0,47,75),(0,49,75), 3.0, 16), "#e74c3c"))
    g.append(("AS5600 模块（门架沉腔）", box_tris(-11.5,11.5,51.5,54,63,87), "#27ae60"))
    # 打印件
    labels = {"joint_frame.stl": "门架 joint_frame", "target_platform.stl": "载物台（中空盒）v0.10",
              "clamp_frame.stl": "压板 clamp_frame", "guide_post.stl": "导轮立柱 guide_post",
              "sensor_mount.stl": "传感器支座 sensor_mount",
              "sheath_clamp.stl": "鞘管卡箍", "pulley.stl": "绳轮 pulley"}
    for name, R, pos, col in PARTS:
        g.append((labels[name], xform(load_stl(name), R, pos), col))
    g.append(("摆杆 swing_arm θ=%d°" % THETA, arm_tris(THETA), "#ca6f1e"))
    g.append(("锄头刀板 blade θ=%d°" % THETA, blade_tris(THETA), "#e67e22"))
    # 被测物（纸）：铺在盒口 z=102、压板夹边；θ=45 刀板压入 2 mm
    g.append(("被测物（纸，铺盒口）", box_tris(51, 99, -6, 40, 102, 102.2), "#f1c40f"))
    # 刀板锁紧 2×M3（沉头在压面）
    scr = []
    for lz in P.BOLT_LZ:
        p0 = (P.BOLT_LX + 2.83, P.BOLT_LY - 2.83, lz)
        p1 = (P.BOLT_LX - 1.0, P.BOLT_LY + 1.0, lz)
        a = math.radians(THETA)
        def gp(q):
            return (q[0]*math.cos(a) + q[1]*math.sin(a), -q[2],
                    P.AXIS_HEIGHT - q[0]*math.sin(a) + q[1]*math.cos(a))
        scr.append(tube_tris(gp(p0), gp(p1), 1.5, 10))
    g.append(("刀板锁紧 M3×8 ×2", np.vstack(scr), "#95a5a6"))
    # 张力传感器 E5（方案 A：门架西侧，梁轴沿 Y，自由端挂绳孔 (-100,-10,38)）
    hx, hy, hz = P.HOOK_XYZ
    beam = box_tris(hx-6.35, hx+6.35, hy, hy+80, hz-6.35, hz+6.35)
    hook = tube_tris((hx, hy-3, hz), (hx, hy+3, hz), 2.25, 14)
    g.append(("E5 张力传感器（平行梁 10kg）", np.vstack([beam, hook]), "#f39c12"))
    # 扭簧（轴装，示意）：螺旋 y[8,14] r=8 + 两腿（定腿走 y[14,16] 缝隙）
    pts = []
    turns, n = 4, 40
    for i in range(n+1):
        t = i/n
        a = 2*math.pi*turns*t
        pts.append((8*math.cos(a), 8+6*t, 75+8*math.sin(a)))
    sp = path_tube(pts, 0.5, 8)
    a = math.radians(THETA)
    sp = np.vstack([sp, path_tube([(pts[0][0], 8, pts[0][2]),
                                   (15*math.sin(a), 10, 75+15*math.cos(a))], 0.5, 8)])
    sp = np.vstack([sp, path_tube([(pts[-1][0], 14, pts[-1][2]),
                                   (0, 15, 67), (0, 15.5, 40)], 0.5, 8)])
    g.append(("回程扭簧（示意）", sp, "#c0392b"))
    # 鞘管（v0.9 F46/PFA 2×1.2，走线 = 水平段 + S 双圆弧 R≈30 + 水平段）
    sp_pts, Rbend = P.sheath_path()
    tube = [(x, ROPE_Y, z) for x, z in sp_pts]
    g.append(("鞘管 F46 2×1.2（走线 v0.9）", path_tube(tube, SHEATH_R, 14), "#8e44ad"))
    # 623ZZ 导轮（Ø10×4，轮心 (71.5,126)，悬臂装于立柱叉耳）+ M3×25 轴 + 螺母
    g.append(("导轮 623ZZ", tube_tris((WHEEL_X, -12.5, WHEEL_Z), (WHEEL_X, -7.5, WHEEL_Z), WHEEL_R, 28), "#2c3e50"))
    g.append(("导轮轴 M3×25 + 螺母", np.vstack([
        tube_tris((WHEEL_X, -32.0, WHEEL_Z), (WHEEL_X, -5.0, WHEEL_Z), 1.5, 12),
        tube_tris((WHEEL_X, -7.4, WHEEL_Z), (WHEEL_X, -5.0, WHEEL_Z), 3.2, 6)]), "#95a5a6"))
    # 腱绳：绳轮切点 → 张力传感器挂绳孔 → 穿鞘管 → 管口出绳 → 绕导轮 → 系绳耳
    aa = math.radians(THETA)
    px = TAB_LX*math.cos(aa) + TAB_LY*math.sin(aa)
    pz = P.AXIS_HEIGHT - TAB_LX*math.sin(aa) + TAB_LY*math.cos(aa)
    dx, dz = px-WHEEL_X, pz-WHEEL_Z; d = math.hypot(dx, dz)
    phi = math.atan2(dz, dx) - math.acos(WHEEL_R/d)
    T = (WHEEL_X + WHEEL_R*math.cos(phi), WHEEL_Z + WHEEL_R*math.sin(phi))
    tangent = (MOTOR_X, ROPE_Y, P.CLAMP_HOLE_Z)          # 绳轮上缘切点（z=33）
    arc = [(66.0, ROPE_Y, P.SHEATH_Z)]                   # 管口出绳
    a0 = -math.pi/2                                       # 轮底入绳切点
    for i in range(17):
        t = a0 + (phi - a0) * i/16
        arc.append((WHEEL_X + WHEEL_R*math.cos(t), ROPE_Y, WHEEL_Z + WHEEL_R*math.sin(t)))
    rope_pts = [tangent, (hx, ROPE_Y, hz)] + tube + arc + [(T[0], ROPE_Y, T[1]), (px, ROPE_Y, pz)]
    g.append(("腱绳（绕传感器→穿鞘管→绕导轮→系绳耳）", path_tube(rope_pts, 0.45, 8), "#e74c3c"))
    return g

# ---------- 实体着色渲染 ----------
def render(groups, fname, elev, azim, title, alpha_map=None):
    fig = plt.figure(figsize=(14, 10))
    ax = fig.add_subplot(111, projection='3d')
    for label, tris, col in groups:
        rgb = np.array(hex2rgb(col))
        alpha = (alpha_map or {}).get(label, 0.96)
        n = np.cross(tris[:,1]-tris[:,0], tris[:,2]-tris[:,0])
        ln = np.linalg.norm(n, axis=1, keepdims=True); ln[ln == 0] = 1
        inten = 0.42 + 0.58*np.abs((n/ln) @ LIGHT)
        fc = np.clip(rgb[None, :] * inten[:, None], 0, 1)
        fc = np.hstack([fc, np.full((len(fc), 1), alpha)])
        ax.add_collection3d(Poly3DCollection(tris, facecolors=fc, edgecolors='none'))
    a = math.radians(THETA)
    tip = (80*math.sin(a), 0, 75+80*math.cos(a))
    ax.text(MOTOR_X, -45, 52, "E1 电机（横放）", color="#2e86c1", fontsize=10, ha='center')
    ax.text(MOTOR_X, -13, 12, "绳轮 y[-14,-6]", color="#d35400", fontsize=10, ha='center')
    ax.text(0, 0, 100, "关节轴 z=75\nKP08×2+φ8轴", color="#1c2833", fontsize=9, ha='center')
    ax.text(tip[0]-10, 0, tip[2]+16, "摆杆+阶梯筋托板 θ=%d°" % THETA, color="#ca6f1e", fontsize=10, ha='center')
    ax.text(96, 20, 96, "锄头刀板 40×40×4\n压面 z=100 压入 2mm", color="#e67e22", fontsize=9)
    ax.text(110, 0, 60, "载物台（中空盒）\n台顶 z=102", color="#8e44ad", fontsize=10)
    ax.text(96, -30, 112, "压板\n(夹纸边)", color="#9b59b6", fontsize=9, ha='center')
    ax.text(-78, -10, 46, "鞘管卡箍×2\n(孔 z=33)", color="#16a085", fontsize=9, ha='center')
    ax.text(72, -46, 142, "导轮立柱\n623ZZ", color="#5d6d7e", fontsize=9, ha='center')
    ax.text(30, -10, 140, "腱绳绕轮→系绳耳", color="#e74c3c", fontsize=9, ha='center')
    ax.text(-70, -26, 80, "鞘管 2×1.2：z33→S弧R30→z121", color="#8e44ad", fontsize=9)
    ax.text(18, 20, 60, "扭簧(轴装)", color="#c0392b", fontsize=9)
    ax.text(66, 55, 78, "AS5600\n沉腔", color="#27ae60", fontsize=9)
    ax.text(-100, 30, 52, "E5 张力传感器\n(支座打印件)", color="#f39c12", fontsize=9, ha='center')
    ax.set_xlim(-225, 115); ax.set_ylim(-105, 105); ax.set_zlim(-8, 165)
    ax.set_box_aspect((340, 210, 173))
    ax.view_init(elev=elev, azim=azim)
    ax.set_axis_off()
    ax.set_title(title, fontsize=13)
    fig.savefig(os.path.join(OUT, fname), dpi=160, bbox_inches='tight')
    plt.close(fig)
    print("渲染:", fname)

def render_detail(groups, fname):
    """刀板/压板/载物台特写：看锄头刀板压在盒口纸上、压板夹住纸边、导轮立柱在台外"""
    keep = ("载物台（中空盒）v0.10", "压板 clamp_frame", "锄头刀板 blade θ=45°",
            "被测物（纸，铺盒口）", "导轮立柱 guide_post", "导轮 623ZZ",
            "鞘管 F46 2×1.2（走线 v0.9）", "腱绳（绕传感器→穿鞘管→绕导轮→系绳耳）",
            "刀板锁紧 M3×8 ×2")
    fig = plt.figure(figsize=(12, 10))
    ax = fig.add_subplot(111, projection='3d')
    for label, tris, col in groups:
        if label not in keep:
            continue
        rgb = np.array(hex2rgb(col))
        alpha = {"载物台（中空盒）v0.10": 0.40, "压板 clamp_frame": 0.55,
                 "被测物（纸，铺盒口）": 0.8}.get(label, 1.0)
        n = np.cross(tris[:,1]-tris[:,0], tris[:,2]-tris[:,0])
        ln = np.linalg.norm(n, axis=1, keepdims=True); ln[ln == 0] = 1
        inten = 0.42 + 0.58*np.abs((n/ln) @ LIGHT)
        fc = np.clip(rgb[None, :] * inten[:, None], 0, 1)
        fc = np.hstack([fc, np.full((len(fc), 1), alpha)])
        ax.add_collection3d(Poly3DCollection(tris, facecolors=fc, edgecolors='none'))
    ax.text(75, 42, 128, "锄头刀板 40×40×4\nθ=45° 压面水平 z=100", color="#e67e22", fontsize=10, ha='center')
    ax.text(75, 50, 108, "压板 4mm（开口 46×44）\n夹住纸边", color="#9b59b6", fontsize=10, ha='center')
    ax.text(104, 0, 60, "载物台中空盒\n空腔 48×46×90", color="#8e44ad", fontsize=10)
    ax.text(72, -40, 140, "导轮立柱（台外）\n叉耳悬臂装 623ZZ", color="#5d6d7e", fontsize=10, ha='center')
    ax.text(40, -16, 132, "鞘管 z=121 → 绕导轮 → 系绳耳", color="#8e44ad", fontsize=9, ha='center')
    ax.set_xlim(30, 110); ax.set_ylim(-48, 52); ax.set_zlim(50, 150)
    ax.set_box_aspect((80, 100, 100))
    ax.view_init(elev=18, azim=-62)
    ax.set_axis_off()
    ax.set_title("锄头刀板 + 压板 + 中空载物台安装特写（D19 v0.10，θ=45°）\n"
                 "纸铺盒口、压板夹边、刀板压入 2 mm；导轮立柱在台外不占载物空间", fontsize=13)
    fig.savefig(os.path.join(OUT, fname), dpi=170, bbox_inches='tight')
    plt.close(fig)
    print("渲染:", fname)

# ---------- 合并 STL 导出 ----------
def export_stl(groups, path):
    total = 0; bad = 0
    chunks = []
    for _, tris, _ in groups:
        if not np.isfinite(tris).all():
            bad += int((~np.isfinite(tris)).any(axis=(1, 2)).sum())
        tris = np.nan_to_num(tris, nan=0.0)
        nrm = np.cross(tris[:,1]-tris[:,0], tris[:,2]-tris[:,0])
        ln = np.linalg.norm(nrm, axis=1, keepdims=True); ln[ln == 0] = 1
        nrm = nrm / ln
        buf = bytearray()
        for k in range(len(tris)):
            buf += struct.pack('<3f', *nrm[k])
            for v in tris[k]:
                buf += struct.pack('<3f', *v)
            buf += struct.pack('<H', 0)
        chunks.append(bytes(buf)); total += len(tris)
    with open(path, 'wb') as f:
        f.write(b"dc-servo-lab assembly_preview (D19 v0.10, theta=45deg, printed parts = real"
                b" STL, standard parts simplified)".ljust(80, b"\x00")[:80])
        f.write(struct.pack('<I', total))
        for c in chunks:
            f.write(c)
    print("STL:", path, "%.1f KB" % (os.path.getsize(path)/1024), "三角面 =", total,
          "（NaN 面已修 %d）" % bad if bad else "（无 NaN 面 ✓）")

if __name__ == "__main__":
    groups = build_groups()
    export_stl(groups, os.path.join(OUT, "assembly_preview.stl"))
    semi = {"载物台（中空盒）v0.10": 0.72, "压板 clamp_frame": 0.80,
            "被测物（纸，铺盒口）": 0.75, "底板 M2 亚克力 300×200×5": 0.18,
            "门架 joint_frame": 0.42}
    render(groups, "assembly_3d_iso.png", 30, -64,
           "单腱鞘腱关节 · 整机装配 3D（D19 v0.10，θ=45° 按压位）\n"
           "锄头刀板 40×40×4（分体）+ 中空载物台 + 压板 ｜ 导轮立柱 ｜ 传感器支座打印件\n"
           "★ 交互查看：Windows「3D 查看器」/3dviewer.net 打开 structure/drawings/assembly_preview.stl",
           alpha_map=semi)
    render(groups, "assembly_3d_side.png", 10, -90,
           "整机装配 3D · 侧视（v0.10：绳轮切线 z33→传感器挂绳孔→卡箍→S弧R30→z121→绕导轮→系绳耳；刀板压面 z=100）",
           alpha_map={"底板 M2 亚克力 300×200×5": 0.25})
    render_detail(groups, "assembly_detail_wheel.png")
