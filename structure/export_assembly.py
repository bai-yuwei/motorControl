# -*- coding: utf-8 -*-
"""
dc-servo-lab 整机装配 3D 导出器（D19 v0.18）
输出：
  1) structure/drawings/assembly_preview.stl —— 全机构装配态合并 STL（θ=45° 按压位）
  2) structure/drawings/assembly_3d_{iso,side,bottom}.png —— 实体着色渲染图
  3) structure/drawings/assembly_detail_wheel.png —— 刀板/压板/载物台安装特写
打印件用 structure/stl/ 真实几何按装配位摆放；电机/KP08/光轴/鞘管/扭簧/张力传感器/
轴承等标准件用简化体（示意装配关系，非采购尺寸精确模型）。

v0.12 修订（实际装配与运动可靠性轮，独立复检发现 v0.11 自检漏检）：
  · 门架止挡改**承槽底生根立柱**（v0.11 悬空块致 3 连通体，已修，断言0 硬校验）；
  · 导轮立柱扫掠减除 1°→0.25°（消除 θ≈36.5° 透镜干涉 0.404mm³）；
  · 槽套 Ø13.6→Ø15（壁厚 0.6→1.9）、轮心 z126→127、SHEATH_Z→121.2；轴长 M3×30→**×25**（尺寸链）；
  · 摆杆托板下延+孔距 10、刀板 y 带 [−2,36]+**锥形沉孔**、绳轮结井→端面绳结腔（不切穿轮缘）；
  · 新增 **e5_fairlead.stl**（E5 自由端绳导向套，替代实心占位）→ 11 STL/12 件；
  · rope_geom 包角 mod 2π 连续化（修负角跳变）。
v0.11 修订（可装配性修复轮，复核 4 处必装缺陷 + 拍板项落地）：
  · 导轮立柱重构：顶梁 + **双叉耳**（Ø3.4 轴孔贯通 y[−18.1,−1.9]，M3×30 轴+螺母锁内圈）
    + **鞘管出口夹持座**（Ø2.2 孔 @y−10/z120——v0.10 出口 118 mm 悬空无锚固已修）；
  · 新增打印件 **pulley_sleeve.stl**（623ZZ U 型槽套，防脱绳，用户拍板②）；
  · sheath_clamp 底座翼缘 + 通顶槽（破壁修复）；swing_arm 托板加宽（热熔孔侧穿修复）；
    阶梯筋抬高 → 首次撞压板角 θ≈49°（超调余量 ≥4°）；pulley 加「结井」绳头锚固；
    sensor_mount M5 孔距 20→**15**（信泰微档案 15/40/15）；整机西移 30 → 载物台落板；
  · 打印件 9 STL/10 件 → **10 STL/11 件**。
v0.10 修订（用户拍板「方案 B」：锄头状刀板 + 中空载物台 + 压板）：
  · 摆杆去圆头/去楔脚，改阶梯筋 + 托板；中空盖框**分体**（blade.stl）2×M3 锁托板；
  · 平台柱头取消 → 载物台改**中空盒**（target_platform.stl）+ **压板**（clamp_frame.stl）；
  · 623ZZ 导轮改**独立立柱**（guide_post.stl）；
  · 张力传感器支座改**打印件**（sensor_mount.stl，底部 2×M3 盲孔 + 顶部 2×M5）。
v0.9 修订：绳轮装配位修正 (-143,-6,18.5)、鞘管走线改 S 形双圆弧
  R≈29.7、腱绳去重零长度线段（此前 32 个三角面 NaN）、新增 E5 传感器组。
"""
import os, math, struct, sys
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import board_mounts as B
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
MOTOR_X, MOTOR_Z = -135.0, 26.5   # 电机轴心（臂系；v0.11 整机渲染均在臂系，底板相对西移 AXIS_X）
PLATE_ORIGIN = B.ORIGIN
PLATE_T = B.PLATE_T
FEET_XY = [(x, y) for x in (10, 290) for y in (10, 190)]  # 板坐标
FOOT_D, FOOT_H, FOOT_THREAD = 16., 10., 5.
FOOT_SCREW, WASHER_T, CLEAR_D = 10., B.WASHER_T, B.CLEAR_D
TABLE_Z = -PLATE_T - FOOT_H
ARM_PRINT_SHIFT = np.array([P.HUB_D/2, 0.0, P.ARM_PRINT_Z])     # 摆杆建模系平移，送印包另行定向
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
        tris += [[ring_p[i], ring_q[j], ring_q[i]], [ring_p[i], ring_p[j], ring_q[j]]]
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

def paper_mesh():
    """仅示意纸面挠曲，边缘固定；非材料仿真。"""
    paper=P.box(44,42,P.SAMPLE_T).translate([53,-4,P.SEAT_Z]).refine(22)
    def sag(v):
        x,y,z=v
        return (x,y,z-2*max(0,1-((x-75)/18)**2)*max(0,1-((y-17)/17)**2))
    m=paper.warp(sag).to_mesh()
    return m.vert_properties[m.tri_verts].astype(float)

# 绳轮：先绕 X 转 90°（件轴 Z→全局 Y），再平移到电机轴上。
# 绕 rx=90 映射 (x,y,z)→(x,−z,y)：件 x 中心 8→全局 x、件 z 中心 4→全局 −y、
# 件 y 中心 8→全局 z。目标轴心 (−135,·,26.5)、槽中心 y=−10 → pos = (−143,−6,18.5)。
PULLEY_POS = (MOTOR_X - 8.0, -6.0, MOTOR_Z - 8.0)
# 槽套装配位：rx(+90) 映射件 z∈[0,5]→y∈[−5,0]，再 +y 平移 −7.5 → 中心落绳平面 y=−10
SLEEVE_POS = (WHEEL_X, -7.5, WHEEL_Z)
PARTS = [
    ("joint_frame.stl",        None, (0, 0, 0),          "#34495e"),
    ("target_platform.stl",    None, (0, 0, 0),          "#8e44ad"),
    ("blade.stl", None, (0,0,P.ST_TOP), "#667c93"),
    ("clamp_frame.stl",        None, (0, 0, P.PAPER_Z),   "#9b59b6"),
    ("guide_post.stl",         None, (0, 0, 0),          "#5d6d7e"),
    ("pulley_sleeve.stl",      rot_mat(rx=90), SLEEVE_POS, "#2c3e50"),
    ("sensor_mount.stl",       None, (0, 0, 0),          "#b9770e"),
    ("e5_fairlead.stl",        None, (0, 0, 0),          "#c0703a"),
    ("sheath_clamp.stl",       None, (-88, -18, 0),      "#16a085"),
    ("sheath_clamp.stl",       None, (-68, -18, 0),      "#148f77"),
    ("pulley.stl",             rot_mat(rx=90), PULLEY_POS, "#d35400"),
]

def mesh(obj):
    m = obj.to_mesh()
    return m.vert_properties[m.tri_verts].astype(float)


def base_support():
    """M11 采购件。M2 按试制版开 28 圆孔及 4 槽，螺纹用公称直径表示。"""
    ox, oy = PLATE_ORIGIN
    holes, _ = B.mechanical(PARTS)
    plate = B.cut_plate(holes, FEET_XY).translate([-ox, -oy, 0])
    engagement = FOOT_SCREW - PLATE_T - WASHER_T
    assert 0 < engagement < FOOT_THREAD < FOOT_H
    assert len(set(FEET_XY)) == 4
    hardware = []
    for tag,solid,col in B.base_fasteners(holes):
        hardware.append((tag,mesh(solid.translate([-ox,-oy,0])),col))
    for u, v in FEET_XY:
        assert min(u, 300-u, v, 200-v) > FOOT_D/2
        x, y = u-ox, v-oy
        def cylinder(z0, z1, r):
            return P.hole_v(x, y, z0, z1, r)
        foot = cylinder(TABLE_Z, -PLATE_T, FOOT_D/2) - cylinder(-PLATE_T-FOOT_THREAD, 0, 1.5)
        washer = cylinder(0, WASHER_T, 3.5) - cylinder(-1, 1, 1.6)
        bolt = cylinder(WASHER_T-FOOT_SCREW, WASHER_T, 1.5) + cylinder(WASHER_T, WASHER_T+3, 2.75)
        hardware.extend([("M11 橡胶机脚", mesh(foot), "#384854"),
                         ("M11 平垫", mesh(washer), "#92a5b3"),
                         ("M11 M3×10", mesh(bolt), "#596f81")])
    return [("底板 M2 亚克力 300×200×5", mesh(plate), "#aeb6bf"), *hardware]


def build_groups(include_boards=True):
    g = base_support()
    # 电机（横放：轴线沿 Y，平行关节轴、垂直摆动面；轴心 (x=-135, z=26.5)）
    x,y,w,d = B.BRACKET
    face = y+d-1.5-PLATE_ORIGIN[1]
    assert MOTOR_X + PLATE_ORIGIN[0] == x+w/2
    # E1 减速箱、机身、编码器仓、输出轴的简化占位，偏轴量待测。
    mot = P.hole_y(MOTOR_X,MOTOR_Z,face-50,face,18.5)
    mot += P.hole_y(MOTOR_X,MOTOR_Z,face-59.3,face-50,16.15)
    shaft = P.hole_y(MOTOR_X,MOTOR_Z,face,face+15,3)
    shaft -= B.block(MOTOR_X-4,face-1,MOTOR_Z-4,8,17,2)
    g.append(("E1 电机 JGB37-520（横放，轴沿Y）", mesh(mot+shaft), "#2e86c1"))
    bracket = B.block(x,y,0,w,d,1.5) + B.block(x,y+d-1.5,0,w,1.5,27)
    for _,u,v in B.SLOTS:
        bracket -= P.hole_v(u,v,-1,2,1.75)
    bracket = bracket.translate([-PLATE_ORIGIN[0],-PLATE_ORIGIN[1],0])
    bracket += P.hole_y(MOTOR_X,27,face,face+1.5,20)
    bracket -= P.M.Manifold.batch_hull([P.hole_y(MOTOR_X,z,face-1,face+2,6.5) for z in (20,34)])
    for angle in np.arange(0,360,60):
        a = math.radians(angle)
        bracket -= P.hole_y(MOTOR_X+15.5*math.cos(a),27+15.5*math.sin(a),face-1,face+2,1.6)
    g.append(("电机 L 支架（示意）", mesh(bracket), "#5d6d7e"))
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
    labels = {"blade.stl":"固定下承框", "joint_frame.stl": "门架 joint_frame", "target_platform.stl": "载物台（中空盒）v0.12",
              "clamp_frame.stl": "压板 clamp_frame", "guide_post.stl": "导轮立柱（双耳通轴+出口座）v0.12",
              "pulley_sleeve.stl": "导轮 U 型槽套 v0.12",
              "sensor_mount.stl": "传感器支座 sensor_mount",
              "e5_fairlead.stl": "E5 双耳导轮架",
              "sheath_clamp.stl": "鞘管卡箍 v0.12", "pulley.stl": "绳轮 pulley（端面绳结腔锚绳）"}
    for name, R, pos, col in PARTS:
        g.append((labels[name], xform(load_stl(name), R, pos), col))
    g.append(("摆杆 swing_arm θ=%d°" % THETA, arm_tris(THETA), "#ca6f1e"))
    g.append(("试样",paper_mesh(),"#f1c40f"))
    for x,y in P.FIXINGS:
        z=P.PAPER_Z+P.CF_T
        g.append(("固定框 M3×14",np.vstack([tube_tris((x,y,z-14),(x,y,z),1.5),
                  tube_tris((x,y,z),(x,y,z+3),2.8)]),"#95a5a6"))
    hx,hy,hz=P.HOOK_XYZ
    g.append(("E5 悬臂梁",mesh(P.e5_beam()),"#f39c12"))
    g.append(("E5 槽套",mesh(P.e5_wheel()),"#148f77"))
    g.append(("E5 623ZZ",tube_tris((hx,hy-2,hz),(hx,hy+2,hz),5,32),"#566573"))
    g.append(("E5 轴",tube_tris((hx,-18,hz),(hx,-4,hz),1.5),"#78909c"))
    for y in P.M4_Y:
        g.append(("M4",mesh(P.hole_v(hx,y,P.BRACKET_Z+4,P.BRACKET_Z+8,3.6)),"#566573"))
    g.append(("E6 TAL221",mesh(P.e6_beam()),"#148f77"))
    g.append(("E6 固定座",load_stl("e6_base.stl"),"#42566a"))
    g.append(("E6 加载垫",load_stl("e6_spacer.stl"),"#e67e22"))
    for x in P.E6_X:
        for y,z,h in [(P.FIX_Y,3.4,16),(P.LOAD_Y,14,18)]:
            g.append(("E6 M3",mesh(P.hole_v(x,y,z-3,z,2.75)+P.hole_v(x,y,z,z+h,1.5)),"#95a5a6"))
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
    # 鞘管（v0.9 F46/PFA 2×1.2，走线 = 水平段 + S 双圆弧 R≈30 + 水平段，末端入立柱出口座孔）
    sp_pts, Rbend = P.sheath_path()
    tube = [(x, ROPE_Y, z) for x, z in sp_pts]
    g.append(("鞘管 F46 2×1.2（走线 v0.12：出口座夹持）", path_tube(tube, SHEATH_R, 14), "#8e44ad"))
    # 623ZZ + 打印 U 型槽套（PARTS 已含槽套 STL 实几何）+ M3×14 轴（v0.13：−Y 沉头穿 Ø3.4 过孔、
    #   +Y 耳 Ø2.5 攻牙免螺母——叉耳外移后 +Y 侧无螺母空间）（叉耳外侧 y<-17.9）
    #   尺寸链：过孔段 10.8+攻牙 2.5+出头 0.7=14
    g.append(("导轮 623ZZ", tube_tris((WHEEL_X, -12.0, WHEEL_Z), (WHEEL_X, -8.0, WHEEL_Z), 5.0, 28), "#1a252f"))
    g.append(("导轮轴 M3×14（−Y 沉头/+Y 攻牙）", np.vstack([
        tube_tris((WHEEL_X, -17.9, WHEEL_Z), (WHEEL_X, -3.9, WHEEL_Z), 1.5, 12),
        tube_tris((WHEEL_X, -20.9, WHEEL_Z), (WHEEL_X, -17.9, WHEEL_Z), 2.75, 6)]), "#95a5a6"))
    # 腱绳：绳轮切点 → 张力传感器挂绳孔 → 穿鞘管 → 管口出绳 → 绕导轮 → 系绳耳
    aa = math.radians(THETA)
    px = TAB_LX*math.cos(aa) + TAB_LY*math.sin(aa)
    pz = P.AXIS_HEIGHT - TAB_LX*math.sin(aa) + TAB_LY*math.cos(aa)
    dx, dz = px-WHEEL_X, pz-WHEEL_Z; d = math.hypot(dx, dz)
    phi = math.atan2(dz, dx) - math.acos(WHEEL_R/d)
    T = (WHEEL_X + WHEEL_R*math.cos(phi), WHEEL_Z + WHEEL_R*math.sin(phi))
    inlet,_,_ = P.inlet_path()          # 绳轮上缘切点（z=33）
    arc = [(sp_pts[-1][0], ROPE_Y, P.SHEATH_Z)]                   # 管口出绳（入立柱出口座孔）
    a0 = -math.pi/2                                       # 轮底入绳切点
    for i in range(17):
        t = a0 + (phi - a0) * i/16
        arc.append((WHEEL_X + WHEEL_R*math.cos(t), ROPE_Y, WHEEL_Z + WHEEL_R*math.sin(t)))
    rope_pts = inlet + tube + arc + [(T[0], ROPE_Y, T[1]), (px, ROPE_Y, pz)]
    g.append(("腱绳（绕传感器→穿鞘管→绕导轮→系绳耳）", path_tube(rope_pts, P.ROPE_R, 8), "#e74c3c"))
    if include_boards:
        ox, oy = PLATE_ORIGIN
        for label, solid, col in B.electronics():
            g.append((label, mesh(solid.translate([-ox, -oy, 0])), col))
    return g

# ---------- 实体着色渲染 ----------
def projection(groups, elev, azim):
    """正交投影。按像素深度遮挡，避免整块底板遮住同一视线上的元件。"""
    transform = rot_mat(rx=elev) @ rot_mat(rz=-90-azim)
    # 画面向右为 X，向上为 Z，观察者朝 +Y。
    tris = np.vstack([tri for _,tri,_ in groups])
    rgb = np.vstack([np.tile(hex2rgb(col), (len(t),1)) for _,t,col in groups])
    normals = np.cross(tris[:,1]-tris[:,0], tris[:,2]-tris[:,0])
    norms = np.maximum(np.linalg.norm(normals,axis=1),1e-12)
    intensity = .47 + .53*np.abs(normals @ LIGHT)/norms
    colors = (255*rgb*intensity[:,None]).astype(np.uint8)
    pts = (tris @ transform.T)[...,[0,2,1]] * [1,-1,1]
    pts -= pts.min(axis=(0,1))
    pts *= 3100/pts[...,0].max()
    w,h = np.ceil(pts.max(axis=(0,1))[:2]).astype(int)+1
    depth = np.full((h,w),np.inf)
    canvas = np.full((h,w,3),255,dtype=np.uint8)
    start = np.ceil(pts.min(axis=1)[:,:2]).astype(int)
    end = np.floor(pts.max(axis=1)[:,:2]).astype(int)
    for (x,y,z), (a,b,c), (d,e,f), (x0,y0), (x1,y1), color in zip(
            pts[:,0], pts[:,1]-pts[:,0], pts[:,2]-pts[:,0], start, end, colors):
        det = a*e-b*d
        if abs(det) < 1e-9 or x1 < x0 or y1 < y0:
            continue
        dx = np.arange(x0,x1+1)-x
        dy = np.arange(y0,y1+1)[:,None]-y
        u,v = (dx*e-dy*d)/det, (dy*a-dx*b)/det
        distance = z+u*c+v*f
        area = np.s_[y0:y1+1,x0:x1+1]
        mask = (u>=-1e-9) & (v>=-1e-9) & (u+v<=1+1e-9) & (distance<depth[area])
        depth[area][mask] = distance[mask]
        canvas[area][mask] = color
    return canvas


def render(groups, fname, elev, azim, title):
    scene = projection(groups, elev, azim)
    height = 11*scene.shape[0]/scene.shape[1]
    fig = plt.figure(figsize=(12, height+1.62))
    ax = fig.add_axes([.5/12, .9/(height+1.62), 11/12, height/(height+1.62)])
    ax.imshow(scene, interpolation='lanczos')
    ax.set_axis_off()
    fig.text(.5, 1-.34/(height+1.62), title, ha="center", va="center", fontsize=15, color="#18384c")
    legend = [("E1 电机", "#236899"), ("E5 测力", "#a85512"),
              ("鞘管卡箍", "#087860"), ("门架与导轮", "#324c63"),
              ("E6 浮台", "#774098"), ("M11 机脚", "#303940"),
              ("M12 主板", "#137352"), ("M13 驱动", "#1463a3"), ("M14 HX711", "#285d83")]
    for x, (text, color) in zip(np.linspace(.08, .92, len(legend)), legend):
        fig.text(x, .51/(height+1.62), text, ha="center", color=color, fontsize=10, weight="bold")
    fig.text(.5, .19/(height+1.62), "D22 主板    PA66 双内螺纹柱 40 mm    /    E2 短柱及散热片为试配尺寸    /    M11 机脚高 10 mm",
             ha="center", fontsize=10, color="#364e60")
    fig.savefig(os.path.join(OUT, fname), dpi=140)
    plt.close(fig)
    print("渲染:", fname)

def render_detail(groups, fname):
    """闭合时俯视及穿过开窗的剖面，单位 mm。"""
    from matplotlib.patches import Rectangle, Circle
    fig,(a,b)=plt.subplots(1,2,figsize=(11,5.4),gridspec_kw={"width_ratios":[1,1.2]})
    navy,orange,green,gold,base="#253750","#e98435","#13867c","#f6d05b","#a8bbd1"
    def block(ax,x,y,w,h,c):
        ax.add_patch(Rectangle((x,y),w,h,facecolor=c,edgecolor="white",linewidth=.8))
    def note(ax,x,y,t,c=navy,size=11):
        ax.text(x,y,t,ha="center",va="center",color=c,fontsize=size)
    for ax in (a,b):
        ax.set_aspect("equal"); ax.axis("off")
    a.set(xlim=(43,107),ylim=(-20,56))
    block(a,46,-11,58,56,base)
    block(a,57,0,36,34,gold)
    for xx,yy in P.FIXINGS: a.add_patch(Circle((xx,yy),2.8,color=navy))
    a.plot([46,50,75],[0,2,17],lw=36,color=orange,solid_capstyle="round")
    a.add_patch(Circle((75,17),5,color=orange))
    note(a,75,51,"俯视  /  四角锁紧，纸边固定",size=14)
    note(a,75,28,"纸样")
    note(a,75,-16,"窗口 36 × 34 mm")
    b.set(xlim=(40,110),ylim=(76,141))
    note(b,75,136,"沿窗心剖面  /  45°",size=14)
    for xx in (46,99): block(b,xx,81,5,17,base)
    for xx in (46,93):
        block(b,xx,98,11,4,navy)
        block(b,xx,102.2,11,4,base)
    xs=np.linspace(53,97,101)
    b.plot(xs,102.1-2*np.maximum(0,1-((xs-75)/18)**2),color="#c69200",lw=2)
    b.add_patch(Circle((75,105.2),5,color=orange))
    b.fill_between([70,80],105.2,114,color=orange)
    b.plot([50,75],[124,114],lw=27,color=orange,solid_capstyle="round")
    note(b,92,119,"一体 R5")
    note(b,75,91,"纸心下凹 2 mm")
    note(b,75,81,"空腔")
    fig.savefig(os.path.join(OUT,"paper_contact.png"),dpi=145,bbox_inches="tight")
    plt.close(fig)
    fig,ax=plt.subplots(figsize=(10,5))
    ax.set(xlim=(-26,63),ylim=(-9,40),aspect="equal")
    ax.axis("off")
    block(ax,-11,0,56,10,navy)
    block(ax,-5,10,6,4,navy)
    block(ax,-5.5,14,47,6,green)
    block(ax,35,20,6,6,orange)
    block(ax,-11,26,56,12,base)
    for y,z,h in [(-2,3.4,16),(38,14,18)]:
        block(ax,y-1.5,z,3,h,"#53677a")
        block(ax,y-2.75,z-3,5.5,3,"#53677a")
    note(ax,17,33,"浮动夹纸台   /   仅右端受支撑")
    note(ax,17,17,"TAL221    1 kg","white")
    note(ax,17,5,"固定底座","white")
    note(ax,17,-5,"沿梁纵剖   /   线缆端固定，加载端悬空   /   单位 mm")
    for x,y,tx,ty,t in [(-2,11,-24,19,"M3×16"),(38,23,48,25,"6 mm 垫块"),(38,12,48,14,"M3×18")]:
        ax.annotate(t,(x,y),(tx,ty),color=navy,arrowprops=dict(arrowstyle="->",color=navy))
    ax.set_title("E6 安装方向与测力路径",fontsize=15)
    fig.tight_layout()
    fig.savefig(os.path.join(OUT,fname),dpi=150,bbox_inches="tight")
    plt.close(fig)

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
        f.write(b"dc-servo-lab assembly_preview (D19 v0.18, theta=45deg, printed parts = real"
                b" STL, standard parts simplified)".ljust(80, b"\x00")[:80])
        f.write(struct.pack('<I', total))
        for c in chunks:
            f.write(c)
    print("STL:", path, "%.1f KB" % (os.path.getsize(path)/1024), "三角面 =", total,
          "（NaN 面已修 %d）" % bad if bad else "（无 NaN 面 ✓）")

if __name__ == "__main__":
    groups = build_groups()
    export_stl(groups, os.path.join(OUT, "assembly_preview.stl"))
    render(groups, "assembly_3d_iso.png", 36, -119,
           "D22 Rev B 与 v0.18 装配    /    主板跨 E5 安装    /    摆杆 45°")
    render(groups, "assembly_3d_side.png", 0, -90,
           "整机侧视  /  M11 防滑机脚 ×4    底板下表面 z = −5 mm    桌面 z = −15 mm")
    render(groups, "assembly_3d_bottom.png", -44, -119,
           "板底视图    /    四角机脚    /    门架和电机支架用螺母锁紧    /    电路板用螺丝向上锁入隔离柱")
    render_detail(groups, "assembly_detail_wheel.png")
