# -*- coding: utf-8 -*-
"""
dc-servo-lab 整机装配 3D 导出器（D19 v0.9）
输出：
  1) structure/drawings/assembly_preview.stl —— 全机构装配态合并 STL（单一
     文件，任意 3D 查看器直接打开，θ=45° 按压工作位；标准件以简化实体表达）
  2) structure/drawings/assembly_3d_iso.png / assembly_3d_side.png —— 实体
     着色渲染图
  3) structure/drawings/assembly_detail_wheel.png —— 柱头导轮安装特写
打印件用 structure/stl/ 真实几何按装配位摆放；电机/KP08/光轴/鞘管/扭簧/张力
传感器等标准件用简化体（示意装配关系，非采购尺寸精确模型）。

v0.9 修订（对齐 gen_print_parts.py 与 structure_revision_v0.9.md §3）：
  · 绳轮装配位 (-135,-17,26.5) → **(-143,-6,18.5)**：此前先旋转后平移未扣件
    自身中心 (8,8)，致绳轮实落 (x=-127, z=34.5)、偏电机轴 (8,8) mm，且槽中心
    y=-21 与绳平面 y=-10 差 11 mm；修正后轴心 (-135,26.5)、槽中心 y=-10。
  · 底板 x[-140,160] → **x[-220,80]**：布局图口径「板坐标 = 全局 + (220,100)」，
    此前整体东移 80 mm，致电机 L 支架悬出板外 20 mm、平台东侧多 80 mm 空板。
  · 鞘管走线：Catmull-Rom 样条（卡箍处下垂到 z=30.95、穿卡箍实体 59/74 mm³、
    曲率半径 14 mm）→ **「水平段 + S 形双圆弧 R≈29.7 + 水平段」**，半径 2.2 →
    **1.0**（管径改 F46/PFA 2×1.2）；起点由骑在绳轮上的 (-135,34.5) 改为
    张力传感器挂绳孔出线 (-100,38) → 管口 (-88,33)。
  · 腱绳：去重零长度线段（此前 32 个三角面顶点 NaN，查看器破面）；系绳点
    lx=-3 → **-2**；新增张力传感器绕绳段。
  · 样品盒 (48,64,-8,8,102,107) → **(46,60,-4,4,102,107)**（对齐压带 x∈[46,59]、y∈[-4,4]）。
  · 摆杆打印系平移 [11,0,8] → **[11,0,12]**（v0.9 耳板贴床）。
  · 新增 **张力传感器（E5 方案 A）**：平行梁 + 洞洞板转接条 + 2×M3 铜柱 + 挂绳孔。
  · 电机 L 支架移到布局图长圆槽处（全局 y[-37,-29]），标注为示意件。
  · 扭簧定腿示意线改走 y[14,16] 缝隙（此前擦 KP08 壳体 0.5 mm）。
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

THETA = 45.0          # 渲染工作位（度）——θ=45 按压工况定格（脚底水平压样品）
LIGHT = np.array([0.45, -0.55, 0.70]); LIGHT = LIGHT / np.linalg.norm(LIGHT)
# v0.9 走线常量（直接取自 gen_print_parts，不再本地复制）
ROPE_Y, WHEEL_X, WHEEL_Z, WHEEL_R = P.ROPE_Y, P.WHEEL_X, P.WHEEL_Z, P.WHEEL_R
TAB_LX, TAB_LY = P.TAB_LX, P.TAB_LY
SHEATH_R = P.SHEATH_OD / 2.0      # 鞘管外半径（2×1.2 → 1.0）
MOTOR_X, MOTOR_Z = -135.0, 26.5   # 电机轴心（横放，轴沿 Y）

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
    """p→q 圆柱面+两端盖；零长度线段退化为球（防除零产生 NaN 面）"""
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
    """摆杆：局部(lx,ly,lz)→全局(lx, −lz, ly)（manifold Rx(+90) 实测
       +Y→+Z 杆上指、+Z→−Y 轴沿 Y），再绕全局Y转 θ，轴心恒落 (0,·,75)。
       注意：load_stl 返回 (N三角,3顶点,3坐标) 三维数组，轴重排必须索引
       最后一轴（坐标分量）。v0.9 打印平移改 +12（扭簧耳板贴床）。"""
    t = load_stl("swing_arm.stl") - np.array([P.HUB_D/2, 0.0, 12.0])
    t = t[..., [0, 2, 1]]          # (lx, lz, ly)
    t[..., 1] = -t[..., 1]         # (lx, −lz, ly)
    R = rot_mat(ry=theta_deg)
    t = t @ R.T
    return t + np.array([0.0, 0.0, P.AXIS_HEIGHT])

# 绳轮：先绕 X 转 90°（件轴 Z→全局 Y），再平移到电机轴上。
# 绕 rx=90 映射 (x,y,z)→(x,−z,y)：件 x 中心 8→全局 x、件 z 中心 4→全局 −y、
# 件 y 中心 8→全局 z。目标轴心 (−135,·,26.5)、槽中心 y=−10 →
# pos = (−135−8, −10+4, 26.5−8) = (−143, −6, 18.5)。
PULLEY_POS = (MOTOR_X - 8.0, -6.0, MOTOR_Z - 8.0)   # = (-143, -6, 18.5) → 槽中心 y=-10、轴心 (-135,26.5)
PARTS = [
    ("joint_frame.stl",        None, (0, 0, 0),          "#34495e"),
    ("target_platform.stl",    None, (0, 0, 0),          "#8e44ad"),
    ("sheath_clamp.stl",       None, (-88, -18, 0),      "#16a085"),
    ("sheath_clamp.stl",       None, (-68, -18, 0),      "#148f77"),
    ("pulley.stl",             rot_mat(rx=90), PULLEY_POS, "#d35400"),
]

def build_groups():
    g = []
    # 底板（亚克力 300×200×5；布局图口径 板坐标 = 全局 + (220,100)）
    g.append(("底板 M2 亚克力 300×200×5", box_tris(-220,80,-100,100,-5,0), "#aeb6bf"))
    # 电机（横放：轴线沿 Y，平行关节轴、垂直摆动面；轴心 (x=-135, z=26.5)）
    mot = tube_tris((MOTOR_X,-63,MOTOR_Z), (MOTOR_X,-33,MOTOR_Z), 18.5, 28)      # 机身 Ø37×30
    mot = np.vstack([mot, tube_tris((MOTOR_X,-33,MOTOR_Z), (MOTOR_X,-27,MOTOR_Z), 16.0, 28)])  # 法兰
    mot = np.vstack([mot, tube_tris((MOTOR_X,-27,MOTOR_Z), (MOTOR_X,-5,MOTOR_Z), 3.0, 16)])    # 轴伸
    g.append(("E1 电机 JGB37-520（横放，轴沿Y）", mot, "#2e86c1"))
    # 电机 L 支架（示意件，实际按到货支架实物校核孔距；移到布局图长圆槽处 y[-37,-29]）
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
    labels = {"joint_frame.stl": "门架 joint_frame", "target_platform.stl": "M9 平台 v0.9",
              "sheath_clamp.stl": "鞘管卡箍", "pulley.stl": "绳轮 pulley"}
    for name, R, pos, col in PARTS:
        t = load_stl(name)
        g.append((labels[name], xform(t, R, pos), col))
    g.append(("摆杆 swing_arm θ=%d°" % THETA, arm_tris(THETA), "#ca6f1e"))
    # 压模式样品（v0.9：放台顶 z=102，对齐压带 x∈[46,59]、y∈[-4,4]）
    g.append(("样品（硅胶 5mm）", box_tris(46, 60, -4, 4, 102, 107), "#f1c40f"))
    # 张力传感器 E5（方案 A：门架西侧，梁轴沿 Y，自由端挂绳孔 (-100,-10,38)）
    hx, hy, hz = P.HOOK_XYZ
    beam = box_tris(hx-6.35, hx+6.35, hy, hy+80, hz-6.35, hz+6.35)      # 平行梁 80×12.7×12.7
    plate = box_tris(hx-10, hx+10, 45, 75, hz-8.4, hz-7.0)              # 洞洞板转接条
    stand = np.vstack([tube_tris((hx-6, 50, 0), (hx-6, 50, hz-8.4), 3.0, 14),
                       tube_tris((hx+6, 70, 0), (hx+6, 70, hz-8.4), 3.0, 14)])  # 2×M3×30 铜柱
    hook = tube_tris((hx, hy-3, hz), (hx, hy+3, hz), 2.25, 14)          # 挂绳孔 Ø4.5
    g.append(("E5 张力传感器（平行梁 10kg）", np.vstack([beam, hook]), "#f39c12"))
    g.append(("传感器转接条 + M3 铜柱", np.vstack([plate, stand]), "#b9770e"))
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
    sheath = [(hx, ROPE_Y, hz)] + [(-88, ROPE_Y, P.CLAMP_HOLE_Z)] + \
             [(x, ROPE_Y, z) for x, z in sp_pts] + [(66.0, ROPE_Y, P.SHEATH_Z)]
    g.append(("鞘管 F46 2×1.2（走线 v0.9）", path_tube(sheath, SHEATH_R, 14), "#8e44ad"))
    # 623ZZ 导轮（Ø10×4，轮心 (71.5,126)，槽内）+ M3 轮轴穿前后壁
    g.append(("导轮 623ZZ", tube_tris((WHEEL_X, -12.5, WHEEL_Z), (WHEEL_X, -7.5, WHEEL_Z), WHEEL_R, 28), "#2c3e50"))
    g.append(("导轮轴 M3×24", tube_tris((WHEEL_X, -17.5, WHEEL_Z), (WHEEL_X, -4.5, WHEEL_Z), 1.5, 12), "#95a5a6"))
    # 腱绳：绳轮切点 → 张力传感器挂绳孔 → 穿鞘管 → 管口出绳 → 绕导轮 → 系绳孔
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
    rope_pts = [tangent, (hx, ROPE_Y, hz)] + arc + [(T[0], ROPE_Y, T[1]), (px, ROPE_Y, pz)]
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
    # 关键标注
    a = math.radians(THETA)
    tip = (80*math.sin(a), 0, 75+80*math.cos(a))
    ax.text(MOTOR_X, -45, 52, "E1 电机（横放）", color="#2e86c1", fontsize=10, ha='center')
    ax.text(MOTOR_X, -13, 12, "绳轮 y[-14,-6]", color="#d35400", fontsize=10, ha='center')
    ax.text(0, 0, 100, "关节轴 z=75\nKP08×2+φ8轴", color="#1c2833", fontsize=9, ha='center')
    ax.text(60, 0, 160, "摆杆+锄脚 θ=%d°" % THETA, color="#ca6f1e", fontsize=10, ha='center')
    ax.text(tip[0]+16, 0, tip[2], "θ=45 锄脚平压\n样品（压深 2.5mm）", color="#ca6f1e", fontsize=9)
    ax.text(84, 0, 108, "M9 平台\n顶 z=102", color="#8e44ad", fontsize=10)
    ax.text(-78, -10, 46, "鞘管卡箍×2\n(孔 z=33)", color="#16a085", fontsize=9, ha='center')
    ax.text(86, -10, 138, "623ZZ 导轮\n(槽内 Ø10)", color="#2c3e50", fontsize=9, ha='center')
    ax.text(30, -10, 140, "腱绳绕轮→系绳耳", color="#e74c3c", fontsize=9, ha='center')
    ax.text(-70, -26, 80, "鞘管 2×1.2：z33→S弧R30→z121", color="#8e44ad", fontsize=9)
    ax.text(18, 20, 60, "扭簧(轴装)", color="#c0392b", fontsize=9)
    ax.text(66, 55, 78, "AS5600\n沉腔", color="#27ae60", fontsize=9)
    ax.text(-100, 30, 52, "E5 张力传感器\n(梁端绕绳 30.7°)", color="#f39c12", fontsize=9, ha='center')
    ax.set_xlim(-225, 95); ax.set_ylim(-105, 105); ax.set_zlim(-8, 165)
    ax.set_box_aspect((320, 210, 173))
    ax.view_init(elev=elev, azim=azim)
    ax.set_axis_off()
    ax.set_title(title, fontsize=13)
    fig.savefig(os.path.join(OUT, fname), dpi=160, bbox_inches='tight')
    plt.close(fig)
    print("渲染:", fname)

def render_detail(groups, fname):
    """导轮安装特写：只画平台/导轮/轮轴/鞘管末段/腱绳/摆杆，柱头敞口槽朝向
       相机，看清 623ZZ 坐在槽里、M3 轴穿前后壁、鞘管孔是真孔"""
    keep = ("M9 平台 v0.9", "导轮 623ZZ", "导轮轴 M3×24",
            "鞘管 F46 2×1.2（走线 v0.9）", "腱绳（绕传感器→穿鞘管→绕导轮→系绳耳）",
            "样品（硅胶 5mm）")
    fig = plt.figure(figsize=(12, 10))
    ax = fig.add_subplot(111, projection='3d')
    for label, tris, col in groups:
        if label not in keep:
            continue
        rgb = np.array(hex2rgb(col))
        alpha = {"M9 平台 v0.9": 0.45, "样品（硅胶 5mm）": 0.6}.get(label, 1.0)
        n = np.cross(tris[:,1]-tris[:,0], tris[:,2]-tris[:,0])
        ln = np.linalg.norm(n, axis=1, keepdims=True); ln[ln == 0] = 1
        inten = 0.42 + 0.58*np.abs((n/ln) @ LIGHT)
        fc = np.clip(rgb[None, :] * inten[:, None], 0, 1)
        fc = np.hstack([fc, np.full((len(fc), 1), alpha)])
        ax.add_collection3d(Poly3DCollection(tris, facecolors=fc, edgecolors='none'))
    ax.text(84, -10, 150, "柱头敞口槽", color="#8e44ad", fontsize=10, ha='center')
    ax.text(71.5, -26, 126, "623ZZ Ø10×4\n坐槽内", color="#2c3e50", fontsize=10, ha='center')
    ax.text(88, 10, 140, "M3×24 轮轴\n穿前后壁+内圈", color="#7f8c8d", fontsize=10, ha='center')
    ax.text(52, -16, 138, "鞘管孔 Ø2.2 真孔\nx[61,66] 壁厚2.10\n管口止于轮前 2.5mm", color="#8e44ad", fontsize=10, ha='center')
    ax.text(20, -20, 128, "绳绕轮 165–183° 后\n切线出槽（另一端连摆杆\n系绳耳 Ø5.0 沿径向）", color="#e74c3c", fontsize=10, ha='center')
    ax.set_xlim(2, 95); ax.set_ylim(-42, 28); ax.set_zlim(80, 160)
    ax.set_box_aspect((93, 70, 80))
    ax.view_init(elev=16, azim=-118)
    ax.set_axis_off()
    ax.set_title("导轮与鞘管出口安装特写（D19 v0.9）——柱头敞口槽嵌 623ZZ，M3 轴穿前后壁；\n"
                 "鞘管孔 Ø2.2 为真孔（壁厚 2.10 mm、孔长 5 mm），管口止于轮前 2.5 mm", fontsize=13)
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
        f.write(b"dc-servo-lab assembly_preview (D19 v0.9, theta=45deg, printed parts = real"
                b" STL, standard parts simplified)".ljust(80, b"\x00")[:80])
        f.write(struct.pack('<I', total))
        for c in chunks:
            f.write(c)
    print("STL:", path, "%.1f KB" % (os.path.getsize(path)/1024), "三角面 =", total,
          "（NaN 面已修 %d）" % bad if bad else "（无 NaN 面 ✓）")

if __name__ == "__main__":
    groups = build_groups()
    export_stl(groups, os.path.join(OUT, "assembly_preview.stl"))
    semi = {"M9 平台 v0.9": 0.75, "样品（硅胶 5mm）": 0.7,
            "底板 M2 亚克力 300×200×5": 0.18, "门架 joint_frame": 0.42}
    render(groups, "assembly_3d_iso.png", 30, -64,
           "单腱鞘腱关节 · 整机装配 3D（D19 v0.9，θ=45° 按压位）\n"
           "绳轮槽中心对齐 y=-10 ｜ 鞘管 2×1.2 走 S 弧 R≈30 ｜ 张力传感器 E5 绕绳测力\n"
           "★ 交互查看：Windows「3D 查看器」/3dviewer.net 打开 structure/drawings/assembly_preview.stl",
           alpha_map=semi)
    render(groups, "assembly_3d_side.png", 10, -90,
           "整机装配 3D · 侧视（v0.9：绳轮切线 z33→传感器挂绳孔→卡箍→S弧→z121 进柱头真孔→绕导轮→系绳耳 r76）",
           alpha_map={"底板 M2 亚克力 300×200×5": 0.25})
    render_detail(groups, "assembly_detail_wheel.png")
