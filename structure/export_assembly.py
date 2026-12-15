# -*- coding: utf-8 -*-
"""
dc-servo-lab 整机装配 3D 导出器（D19 v0.5）
输出：
  1) structure/drawings/assembly_preview.stl —— 全机构装配态合并 STL（单一
     文件，任意 3D 查看器直接打开，θ=45° 按压工作位；标准件以简化实体表达）
  2) structure/drawings/assembly_3d_iso.png / assembly_3d_side.png —— 实体
     着色渲染图（替换线框版）
打印件用 structure/stl/ 真实几何按装配位摆放；电机/KP08/光轴/鞘管/扭簧等
标准件用简化体（示意装配关系，非采购尺寸精确模型）。
"""
import os, math, struct
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Line3DCollection, Poly3DCollection

plt.rcParams['font.family'] = ['Microsoft YaHei', 'SimHei']
plt.rcParams['axes.unicode_minus'] = False

HERE = os.path.dirname(os.path.abspath(__file__))
STL = os.path.join(HERE, "stl")
OUT = os.path.join(HERE, "drawings")

THETA = 45.0          # 渲染工作位（度）——θ=45 按压工况定格（脚底水平触台）
LIGHT = np.array([0.45, -0.55, 0.70]); LIGHT = LIGHT / np.linalg.norm(LIGHT)
# v0.8 走线常量（与 gen_print_parts.py 同步）
ROPE_Y, WHEEL_X, WHEEL_Z, WHEEL_R = -10.0, 71.5, 126.0, 5.0
TAB_LX, TAB_LY = -3.0, 76.0

# ---------- 基础工具 ----------
def load_stl(name):
    with open(os.path.join(STL, name), 'rb') as f:
        f.read(80); n = struct.unpack('<I', f.read(4))[0]
        tris = []
        for _ in range(n):
            v = struct.unpack('<12fH', f.read(50))
            tris.append([v[3:6], v[6:9], v[9:12]])
    return np.array(tris, dtype=float)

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
    """p→q 圆柱面+两端盖"""
    p, q = np.array(p, float), np.array(q, float)
    ax = q - p; L = np.linalg.norm(ax); ax = ax / L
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

def path_tube(points, r, seg=16):
    return np.vstack([tube_tris(points[i], points[i+1], r, seg) for i in range(len(points)-1)])

def smooth_path(pts, n=14):
    """Catmull-Rom 样条加密——PTFE 管实际就是这种连续缓弯（曲率半径 ≫ 20mm
       许用值），不是折线；渲染按真实可弯形态画"""
    P = [np.array(p, float) for p in pts]
    P = [P[0]] + P + [P[-1]]
    out = []
    for i in range(1, len(P)-2):
        p0, p1, p2, p3 = P[i-1], P[i], P[i+1], P[i+2]
        for t in np.linspace(0, 1, n, endpoint=False):
            q = 0.5*((2*p1) + (-p0+p2)*t + (2*p0-5*p1+4*p2-p3)*t**2
                     + (-p0+3*p1-3*p2+p3)*t**3)
            out.append(tuple(q))
    out.append(tuple(P[-2]))
    return out

def hex2rgb(h):
    h = h.lstrip('#')
    return tuple(int(h[i:i+2], 16)/255 for i in (0, 2, 4))

# ---------- 打印件（STL 实几何 → 装配位） ----------
def arm_tris(theta_deg):
    """摆杆：局部(lx,ly,lz)→全局(lx, −lz, ly)（manifold Rx(+90) 实测
       +Y→+Z 杆上指、+Z→−Y 轴沿 Y），再绕全局Y转 θ，轴心恒落 (0,·,75)。
       注意：load_stl 返回 (N三角,3顶点,3坐标) 三维数组，轴重排必须索引
       最后一轴（坐标分量）——此前误取顶点轴致模型自重叠错位，已修。"""
    t = load_stl("swing_arm.stl") - np.array([11.0, 0.0, 8.0])
    t = t[..., [0, 2, 1]]          # (lx, lz, ly)
    t[..., 1] = -t[..., 1]         # (lx, −lz, ly)
    R = rot_mat(ry=theta_deg)
    t = t @ R.T
    return t + np.array([0.0, 0.0, 75.0])

PARTS = [
    ("joint_frame.stl",        None, (0, 0, 0),          "#34495e"),
    ("target_platform.stl",    None, (0, 0, 0),          "#8e44ad"),
    ("sheath_clamp.stl",       None, (-88, -18, 0),      "#16a085"),
    ("sheath_clamp.stl",       None, (-68, -18, 0),      "#148f77"),
    ("pulley.stl",             rot_mat(rx=90), (-135, -17, 26.5), "#d35400"),
]

def build_groups():
    g = []
    # 底板（亚克力 300×200×5，全局 x[-140,160] y[-100,100]）
    g.append(("底板 M2 亚克力 300×200×5", box_tris(-140,160,-100,100,-5,0), "#aeb6bf"))
    # 电机（v0.7 横放：轴线沿 Y，平行关节轴、垂直摆动面；轴心 (x=-135, z=26.5)）
    mot = tube_tris((-135,-63,26.5), (-135,-33,26.5), 18.5, 28)      # 机身 Ø37×30
    mot = np.vstack([mot, tube_tris((-135,-33,26.5), (-135,-27,26.5), 16.0, 28)])  # 法兰
    mot = np.vstack([mot, tube_tris((-135,-27,26.5), (-135,-5,26.5), 3.0, 16)])    # 轴伸（绳轮 y[-17,-9]）
    g.append(("E1 电机 JGB37-520（横放，轴沿Y）", mot, "#2e86c1"))
    g.append(("电机 L 支架", box_tris(-160,-110,-66,-60,0,50), "#5d6d7e"))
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
    labels = {"joint_frame.stl": "门架 joint_frame", "target_platform.stl": "M9 平台 v0.8",
              "sheath_clamp.stl": "鞘管卡箍", "pulley.stl": "绳轮 pulley"}
    for name, R, pos, col in PARTS:
        t = load_stl(name)
        g.append((labels[name], xform(t, R, pos), col))
    g.append(("摆杆 swing_arm θ=%d°" % THETA, arm_tris(THETA), "#ca6f1e"))
    # 压模式样品（v0.7：放台顶 z=102，θ≈40° 起被锄脚平压）
    g.append(("样品（硅胶 5mm）", box_tris(48, 64, -8, 8, 102, 107), "#f1c40f"))
    # 扭簧（轴装，示意）：螺旋 y[8,14] r=8 + 两腿
    pts = []
    turns, n = 4, 40
    for i in range(n+1):
        t = i/n
        a = 2*math.pi*turns*t
        pts.append((8*math.cos(a), 8+6*t, 75+8*math.sin(a)))
    sp = path_tube(pts, 0.5, 8)
    a = math.radians(THETA)
    sp = np.vstack([sp, path_tube([(pts[0][0], 8, pts[0][2]), (15*math.sin(a), 10, 75+15*math.cos(a))], 0.5, 8)])
    sp = np.vstack([sp, path_tube([(pts[-1][0], 14, pts[-1][2]), (0, 15, 67), (0, 17, 40)], 0.5, 8)])
    g.append(("回程扭簧（示意）", sp, "#c0392b"))
    # 鞘管（PTFE 4×2，v0.8 走线：z=34 水平→样条缓弯→z=121 进柱头孔、
    #   管口 x=67.5 止于轮前——样条加密=连续缓弯（PTFE 可弯，R≫20mm），非折线）
    sheath = [(-135,-10,34.5), (-88,-10,34), (-60,-10,34), (-25,-10,75),
              (10,-10,110), (40,-10,121), (67.5,-10,121)]
    g.append(("鞘管 PTFE（走线 v0.8）", path_tube(smooth_path(sheath), 2.2, 14), "#8e44ad"))
    # 623ZZ 导轮（Ø10×4，轮心 (71.5,126)，槽内）+ M3 轮轴穿前后壁（可见安装方式）
    g.append(("导轮 623ZZ", tube_tris((WHEEL_X, -12.5, WHEEL_Z), (WHEEL_X, -7.5, WHEEL_Z), WHEEL_R, 28), "#2c3e50"))
    g.append(("导轮轴 M3×24", tube_tris((WHEEL_X, -16.5, WHEEL_Z), (WHEEL_X, -3.5, WHEEL_Z), 1.5, 12), "#95a5a6"))
    # 腱绳：管口(67.5,121)→轮底切点→绕轮（底→东→顶）→直线连系绳耳孔
    a = math.radians(THETA)
    px = TAB_LX*math.cos(a) + TAB_LY*math.sin(a)
    pz = 75 - TAB_LX*math.sin(a) + TAB_LY*math.cos(a)
    dx, dz = px-WHEEL_X, pz-WHEEL_Z; d = math.hypot(dx, dz)
    phi = math.atan2(dz, dx) - math.acos(WHEEL_R/d)
    T = (WHEEL_X + WHEEL_R*math.cos(phi), WHEEL_Z + WHEEL_R*math.sin(phi))
    arc = [(67.5, ROPE_Y, 121.0)]          # 管口出绳
    a0 = -math.pi/2                       # 轮底入绳切点
    for i in range(17):
        t = a0 + (phi - a0) * i/16
        arc.append((WHEEL_X + WHEEL_R*math.cos(t), ROPE_Y, WHEEL_Z + WHEEL_R*math.sin(t)))
    rope_pts = arc + [(T[0], ROPE_Y, T[1]), (px, ROPE_Y, pz)]
    g.append(("腱绳（管口→绕轮→系绳耳）", path_tube(rope_pts, 0.45, 8), "#e74c3c"))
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
    ax.text(-135, -45, 52, "E1 电机（横放）", color="#2e86c1", fontsize=10, ha='center')
    ax.text(-131, -13, 12, "绳轮", color="#d35400", fontsize=10, ha='center')
    ax.text(0, 0, 100, "关节轴 z=75\nKP08×2+φ8轴", color="#1c2833", fontsize=9, ha='center')
    ax.text(60, 0, 160, "摆杆+锄脚 θ=%d°" % THETA, color="#ca6f1e", fontsize=10, ha='center')
    ax.text(tip[0]+16, 0, tip[2], "θ=45 锄脚平压\n样品（正面按压）", color="#ca6f1e", fontsize=9)
    ax.text(84, 0, 108, "M9 平台\n顶 z=102", color="#8e44ad", fontsize=10)
    ax.text(-78, -10, 46, "鞘管卡箍×2\n(孔 z=34)", color="#16a085", fontsize=9, ha='center')
    ax.text(86, -10, 138, "623ZZ 导轮\n(槽内 Ø10)", color="#2c3e50", fontsize=9, ha='center')
    ax.text(30, -10, 140, "腱绳绕轮→系绳耳", color="#e74c3c", fontsize=9, ha='center')
    ax.text(-70, -26, 80, "鞘管 z34→缓弯→z121", color="#8e44ad", fontsize=9)
    ax.text(18, 20, 60, "扭簧(轴装)", color="#c0392b", fontsize=9)
    ax.text(66, 55, 78, "AS5600\n沉腔", color="#27ae60", fontsize=9)
    ax.set_xlim(-215, 165); ax.set_ylim(-105, 105); ax.set_zlim(-8, 160)
    ax.set_box_aspect((380, 210, 168))
    ax.view_init(elev=elev, azim=azim)
    ax.set_axis_off()
    ax.set_title(title, fontsize=13)
    fig.savefig(os.path.join(OUT, fname), dpi=160, bbox_inches='tight')
    plt.close(fig)
    print("渲染:", fname)

def render_detail(groups, fname):
    """导轮安装特写：只画平台/导轮/轮轴/鞘管末段/腱绳/摆杆，柱头敞口槽朝向
       相机，看清 623ZZ 坐在槽里、M3 轴穿前后壁——回应「悬空块怎么装」"""
    keep = ("M9 平台 v0.8", "导轮 623ZZ", "导轮轴 M3×24",
            "鞘管 PTFE（走线 v0.8）", "腱绳（管口→绕轮→系绳耳）",
            "样品（硅胶 5mm）")
    fig = plt.figure(figsize=(12, 10))
    ax = fig.add_subplot(111, projection='3d')
    for label, tris, col in groups:
        if label not in keep:
            continue
        rgb = np.array(hex2rgb(col))
        alpha = {"M9 平台 v0.8": 0.45, "样品（硅胶 5mm）": 0.6}.get(label, 1.0)
        n = np.cross(tris[:,1]-tris[:,0], tris[:,2]-tris[:,0])
        ln = np.linalg.norm(n, axis=1, keepdims=True); ln[ln == 0] = 1
        inten = 0.42 + 0.58*np.abs((n/ln) @ LIGHT)
        fc = np.clip(rgb[None, :] * inten[:, None], 0, 1)
        fc = np.hstack([fc, np.full((len(fc), 1), alpha)])
        ax.add_collection3d(Poly3DCollection(tris, facecolors=fc, edgecolors='none'))
    ax.text(84, -10, 150, "柱头敞口槽", color="#8e44ad", fontsize=10, ha='center')
    ax.text(71.5, -26, 126, "623ZZ Ø10×4\n坐槽内", color="#2c3e50", fontsize=10, ha='center')
    ax.text(88, 10, 140, "M3×24 轮轴\n穿前后壁+内圈", color="#7f8c8d", fontsize=10, ha='center')
    ax.text(58, -16, 138, "鞘管孔 Ø4.3 进槽\n管口止于轮前 4mm", color="#8e44ad", fontsize=10, ha='center')
    ax.text(20, -20, 128, "绳绕轮 162–180° 后\n切线出槽（另一端连摆杆\n系绳耳，见整机图）", color="#e74c3c", fontsize=10, ha='center')
    ax.set_xlim(2, 95); ax.set_ylim(-42, 28); ax.set_zlim(80, 160)
    ax.set_box_aspect((93, 70, 80))
    ax.view_init(elev=16, azim=-118)
    ax.set_axis_off()
    ax.set_title("导轮安装特写（D19 v0.8）——柱头顶+西敞口槽嵌 623ZZ，M3 轴穿前后壁；\n"
                 "鞘管孔自西进槽、管口止于轮前 4mm，绳绕轮后直线连摆杆系绳耳", fontsize=13)
    fig.savefig(os.path.join(OUT, fname), dpi=170, bbox_inches='tight')
    plt.close(fig)
    print("渲染:", fname)

# ---------- 合并 STL 导出 ----------
def export_stl(groups, path):
    total = sum(len(t) for _, t, _ in groups)
    with open(path, 'wb') as f:
        f.write(b"dc-servo-lab assembly_preview (theta=45deg, printed parts = real STL,"
                b" standard parts simplified)".ljust(80, b"\x00")[:80])
        f.write(struct.pack('<I', total))
        for _, tris, _ in groups:
            nrm = np.cross(tris[:,1]-tris[:,0], tris[:,2]-tris[:,0])
            ln = np.linalg.norm(nrm, axis=1, keepdims=True); ln[ln == 0] = 1
            nrm = nrm / ln
            for k in range(len(tris)):
                f.write(struct.pack('<3f', *nrm[k]))
                for v in tris[k]:
                    f.write(struct.pack('<3f', *v))
                f.write(struct.pack('<H', 0))
    print("STL:", path, "%.1f KB" % (os.path.getsize(path)/1024), "三角面 =", total)

if __name__ == "__main__":
    groups = build_groups()
    export_stl(groups, os.path.join(OUT, "assembly_preview.stl"))
    semi = {"M9 平台 v0.8": 0.75, "样品（硅胶 5mm）": 0.7,
            "底板 M2 亚克力 300×200×5": 0.18, "门架 joint_frame": 0.42}
    render(groups, "assembly_3d_iso.png", 30, -64,
           "单腱鞘腱关节 · 整机装配 3D（D19 v0.8，θ=45° 按压位）\n"
           "锄头脚一体摆杆 + 矮平台 + 623ZZ 导轮系绳耳（绳全程过轮无急折）\n"
           "★ 交互查看：Windows「3D 查看器」/3dviewer.net 打开 structure/drawings/assembly_preview.stl",
           alpha_map=semi)
    render(groups, "assembly_3d_side.png", 10, -90,
           "整机装配 3D · 侧视（v0.8：绳轮 z34→卡箍→缓弯→z121 进槽绕导轮→系绳耳 r76）",
           alpha_map={"底板 M2 亚克力 300×200×5": 0.25})
    render_detail(groups, "assembly_detail_wheel.png")
