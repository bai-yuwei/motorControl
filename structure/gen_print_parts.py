# -*- coding: utf-8 -*-
"""
dc-servo-lab 关节机构定制打印件生成器（D19）
依据：docs/hardware/hardware_design.md §0.2 腱鞘传动结构 + KP08 标准轴承座实测尺寸。
原则：精密配合（轴承孔）全部交给 KP08 标准件；打印件只开螺栓孔/热熔螺母孔并留装配间隙。
输出：structure/stl/*.stl（二进制 STL，单位 mm，Z 轴朝上，底面 Z=0 贴打印床）。

标准件尺寸（已核实）：
  KP08 立式轴承座：螺栓孔距 42mm（沿座长 55 方向=X）、孔径 M5、base-to-center 15mm、
    座宽 29（沿轴 Y）、总高 29、内圈顶丝锁轴
  φ8 光轴；JGB37-520 输出轴 Ø6 D 型（平面距轴心 2mm）
  AS5600 模块 PCB 22×23×1.6、芯片凸出约 1.75；配套磁铁 Ø6×2（径向充磁）

装配坐标系（所有件同系，便于核对）：
  底板面 z=0；关节轴心 (x=0, z=75)，轴沿 Y；摆杆绕轴在 X-Z 平面内摆动（示意图侧视一致）。
  joint_frame 一体打印：底板(76×108×6) + 两座塔（y[14,54]/[-54,-14]，z[6,89]，宽 x±38）
    + 底部连梁（z[6,20]，y[-14,14]）。
    每塔开 KP08 承槽（x[-28,28]，y[14,48]/[-48,-14]，z[60,89]，朝内侧+顶敞开）：
    KP08 坐槽底 z=60（base-to-center 15 → 轴心 z=75），2×M5×16 螺栓 + M5 热熔螺母
    锁槽底（孔 x=±21, y=±31）；座顶与塔顶 z=89 平齐。
    +Y 塔后壁 y[48,54]：轴穿孔 Ø9（y[46.5,55]）+ 外侧 AS5600 沉腔 23(X)×24(Z)×2.5
    （y[51.5,54]，PCB 背面与壁外侧面平齐、芯片伸入 Ø9 孔）+ 腔底 2×M2.5 自攻孔。
    -Y 塔镜像，仅承槽+轴穿孔。
  轴 φ8×93（y[-46,47]）：KP08 内圈顶丝锁轴；+Y 端 y[47,49] 粘磁铁 Ø6×2，
    芯片面 y≈50.65，气隙 ≈1.65mm（规格 0.5–3mm）。
    回程 = 轴装扭转弹簧（内径 8、线径 1.0、体宽 ≤6，套轴 y[8,14]）：
    动腿入摆杆耳板孔（r=15，耳板 y[8,12]，孔 Ø3.2 沿 Y）；
    定腿入 +Y 塔内侧面竖直锚孔（x=0, z=40，孔沿 Y Ø3.2×深8，腿长 ≈35mm）。
    两腿初始 ≈180° 分布，静息角居中，±45° 各方向缠绕。
  swing_arm 摆杆：轮毂 Ø22×16（y[-8,8]）套 φ8 轴（过盈+点胶+M3 自攻顶丝 -X 侧）；
    杆身 14(X)×8(Y)×80；末端圆头 R7，腱绳锚孔 Ø3.2 穿圆头中心（r=80）；
    扭簧耳板 y[8,12]，耳孔 Ø3.2 沿 Y（r=15）。
  pulley 绳轮：Ø6 D 孔直装电机轴，轮缘腱绳槽（宽 1.2×深 1.0）。
"""
import struct, os, math
import manifold3d as M

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "stl")
os.makedirs(OUT, exist_ok=True)

# ---------- 全局设计参数 ----------
AXIS_HEIGHT  = 75.0     # 关节轴心离底板高
DECK_Z       = AXIS_HEIGHT - 15.0   # 60，承槽底=KP08 底面
TOWER_TOP    = DECK_Z + 29.0        # 89，塔顶=KP08 顶面
BLOCK_Y      = 31.0     # KP08 中心（两塔对称 ±31）
BOLT_X       = 21.0     # KP08 螺栓孔 x=±21（孔距 42）
POCKET_X     = 28.0     # 承槽半宽（座长 55 → ±27.5 + 0.5）
WALL_Y0, WALL_Y1 = 48.0, 54.0       # 后壁
TOWER_Y0     = 14.0     # 塔内侧面（空腔 28 > 轮毂 16）
TOWER_X      = 76.0     # 塔宽（x±38，承槽 ±28 外留 10mm 侧壁）
SHAFT_HOLE   = 7.9      # 摆杆轮毂轴孔（过盈+点胶）
KP08_BOLT_D  = 7.3      # M5 热熔螺母孔（Ø7.3×深8）
ARM_LEN      = 80.0     # 摆杆轴心到末端（=腱绳锚孔半径）
ARM_W        = 14.0     # 杆身宽（X，摆动面内）
ARM_T        = 8.0      # 杆身厚（Y，沿轴）
HUB_D        = 22.0
HUB_W        = 16.0     # 轮毂沿轴（Y）
TAB_R        = 15.0     # 扭簧耳孔半径（弹簧体半径≈8，腿伸到 15）
CLEAR_HOLE3  = 3.4
FOOT_T       = 6.0
BASE_X0, BASE_X1 = -44.0, 44.0     # 底板比塔(x±38)宽，四角 M3 孔塔外可上螺栓
BASE_Y0, BASE_Y1 = -54.0, 54.0

def box(x, y, z, cx=False):
    return M.Manifold.cube([x, y, z], cx)

def cyl(h, r, cx=False):
    return M.Manifold.cylinder(h, r, r, center=cx)

def ring(h, r_out, r_in, cx=False):
    return cyl(h, r_out, cx) - cyl(h, r_in, cx)

def intersect(a, b):
    return M.Manifold.batch_boolean([a, b], M.OpType.Intersect)

def hole_v(x, y, z0, z1, r):
    return cyl(z1 - z0, r, cx=True).translate([x, y, (z0 + z1) / 2])

def hole_x(y, z, x0, x1, r):
    return cyl(x1 - x0, r, cx=True).rotate([0, 90, 0]).translate([(x0 + x1) / 2, y, z])

def hole_y(x, z, y0, y1, r):
    return cyl(y1 - y0, r, cx=True).rotate([90, 0, 0]).translate([x, (y0 + y1) / 2, z])

def save(mf, name):
    mesh = mf.to_mesh()
    verts = mesh.vert_properties
    tris = mesh.tri_verts
    with open(os.path.join(OUT, name), "wb") as f:
        f.write(("dc-servo-lab " + name).ljust(80, "\x00").encode("ascii", "ignore")[:80])
        f.write(struct.pack("<I", len(tris)))
        for t in tris:
            p0, p1, p2 = verts[t[0]], verts[t[1]], verts[t[2]]
            ax, ay, az = p1[0]-p0[0], p1[1]-p0[1], p1[2]-p0[2]
            bx, by, bz = p2[0]-p0[0], p2[1]-p0[1], p2[2]-p0[2]
            f.write(struct.pack("<3f", ay*bz-az*by, az*bx-ax*bz, ax*by-ay*bx))
            for p in (p0, p1, p2):
                f.write(struct.pack("<3f", float(p[0]), float(p[1]), float(p[2])))
            f.write(struct.pack("<H", 0))
    xs = [v[0] for v in verts]; ys = [v[1] for v in verts]; zs = [v[2] for v in verts]
    print("%-20s 面=%-6d 体积=%6.0fmm³ 包围盒=%.1f×%.1f×%.1f status=%s genus=%d" %
          (name, len(tris), mf.volume(),
           max(xs)-min(xs), max(ys)-min(ys), max(zs)-min(zs), mf.status(), mf.genus()))

# ============================================================
# 1) joint_frame 门架（一体打印）
# ============================================================
def make_frame():
    f = box(BASE_X1-BASE_X0, BASE_Y1-BASE_Y0, FOOT_T).translate([BASE_X0, BASE_Y0, 0])
    for sgn in (-1, 1):
        # 塔体
        y0 = TOWER_Y0 if sgn > 0 else -WALL_Y1
        tower = box(TOWER_X, WALL_Y1-TOWER_Y0, TOWER_TOP-FOOT_T).translate([-TOWER_X/2, y0, FOOT_T])
        f = f + tower
        # KP08 承槽（朝内侧+顶敞开）
        py0 = TOWER_Y0 if sgn > 0 else -WALL_Y0
        pocket = box(2*POCKET_X, WALL_Y0-TOWER_Y0, 40).translate([-POCKET_X, py0, DECK_Z])
        f = f - pocket
        # KP08 螺栓热熔孔 ×2（Ø7.3×8 自槽底 z=60 向下）
        for xx in (-BOLT_X, BOLT_X):
            f = f - hole_v(xx, sgn*BLOCK_Y, DECK_Z-8, DECK_Z+1, KP08_BOLT_D/2)
        # 后壁轴穿孔 Ø9
        if sgn > 0:
            f = f - hole_y(0, AXIS_HEIGHT, 46.5, 55, 4.5)   # +Y：通到沉腔
        else:
            f = f - hole_y(0, AXIS_HEIGHT, -55, -46.5, 4.5)  # -Y：通穿
    # +Y 后壁外侧 AS5600 矩形沉腔 23(X)×24(Z)×2.5（y[51.5,54]）
    f = f - box(23, 3, 24, cx=True).translate([0, 52.75, AXIS_HEIGHT])
    # 沉腔底 2×M2.5 自攻孔（模块角孔位 ±8.75×±8.5，深 2）
    for xx in (-8.75, 8.75):
        for zz in (AXIS_HEIGHT-8.5, AXIS_HEIGHT+8.5):
            f = f - hole_y(xx, zz, 49.5, 51.6, 1.25)
    # 底部连梁（z[6,20]，y[-14,14]，顶面 z=20 远低于摆杆最低扫掠）
    tie = box(TOWER_X, 2*TOWER_Y0, 14).translate([-TOWER_X/2, -TOWER_Y0, FOOT_T])
    f = f + tie
    # 扭簧定腿锚孔（沿 Y 入 +Y 塔内侧面，x=0, z=40 即轴下方 r=35，Ø3.2×深8）
    f = f - hole_y(0, 40, 13.5, 22, 1.6)
    # 底板 M3 通孔 ×4（角部，塔外 x=±41，自下而上 M3+螺母锁亚克力底板）
    for xx in (-41.0, 41.0):
        for yy in (BASE_Y0+6, BASE_Y1-6):
            f = f - hole_v(xx, yy, -1, FOOT_T+1, CLEAR_HOLE3/2)
    return f

# ============================================================
# 2) swing_arm 摆杆（平躺打印：轮毂轴沿局部 Z，杆身沿局部 Y，耳板沿 +X 侧）
#    装配映射：局部 Z→全局 Y（轴）、局部 Y→全局 Z（上）、局部 X→全局 X
# ============================================================
def make_arm():
    hub = cyl(HUB_W, HUB_D/2, cx=True)
    bar = box(ARM_W, ARM_LEN, ARM_T).translate([-ARM_W/2, 0, -ARM_T/2])
    tip = cyl(ARM_T, ARM_W/2, cx=True).translate([0, ARM_LEN, 0])
    # 扭簧耳板：轮毂端面（局部 z=8）外伸 y[8,12]，径向 r=10..20，宽 12（局部 X）
    tab = box(12, 10, 4).translate([-6, 10, 8])
    body = hub + bar + tip + tab
    body = body - hole_v(0, 0, -HUB_W/2-2, HUB_W/2+2, SHAFT_HOLE/2)   # 轴孔
    body = body - hole_v(0, ARM_LEN, -ARM_T/2-2, ARM_T/2+2, 1.6)      # 腱绳锚孔 Ø3.2
    body = body - hole_v(0, TAB_R, 7, 13, 1.6)                        # 扭簧耳孔 Ø3.2
    body = body - hole_x(0, 0, -HUB_D/2-2, -HUB_D/2+3, 1.25)          # 顶丝孔 M3 自攻
    return body.translate([HUB_D/2, 0, HUB_W/2])

# ============================================================
# 3) pulley 绳轮（平躺打印，轴孔沿 Z）：Ø6 D 孔直装电机轴 + 轮缘腱绳槽
# ============================================================
def make_pulley():
    disc = cyl(8.0, 7.0)
    band = ring(14, 8.0, 6.0, cx=True)
    slab = box(20, 20, 1.2, cx=True).translate([0, 0, 4.0])
    disc = disc - intersect(band, slab)
    bore = cyl(12, 3.15, cx=True).translate([0, 0, 4.0])
    flat_cut = box(12.6, 2.15, 12).translate([-3.15, -3.15, -2])   # D 平面距轴心 2.0
    disc = disc - (bore - flat_cut)
    return disc.translate([8.0, 8.0, 0])

# ============================================================
# 4) M9 接触目标支架（D19 补充；2026-12-13 用户细化三点需求后定稿）
#    需求：① 台面高度可调 ② 中心开槽/洞（摆杆尖端戳穿测试物，下方无支撑）
#          ③ 上方压板夹紧测试物
#    运动学校核：摆杆末端下弧面 z=68+80cosθ（θ∈[0,45°]→z 155→124.6，x 0→56.6），
#      尖端 r=7 沿 ~40° 斜线穿过台面平面 → 戳穿窗口沿 X 拉长并**向摆杆侧开口**，
#      尖端路径全程在窗口内无摩擦。
#    布局（全局坐标，支架整体 M3 螺栓锁 M2 亚克力底板，名义中心 x=64）：
#      窗口全局 x∈[38,64]、y∈[-7,7]；尖端最深点 x+7=63.6 ✓；立柱全局 x≥71 ✓ 无碰。
#    target_stand_frame（局部，打印后按名义位装配）：底板 52×40×5（4×M3 @±22,±15）
#      + 双立柱 (x=14, y=±12)，12×10，z5→140；立柱 Ø3.4 销孔沿 Y @ z=116/124/132 三档
#      （档间 8mm，孔间壁 4.6mm；M3×16 螺栓+垫圈，头朝 +Y 凸出 ≈3.5mm 作承托面）。
#    target_table：台面 52×40×8；立柱滑槽 12.6×10.6 通槽（x∈[7.7,20.3]，y=±[6.7,17.3]，
#      沿 X 推入）；台面底搁螺栓头 → 台面顶 = 档+3.5+8 = 127.5/135.5/143.5 三档，
#      戳穿深度（θ=45 尖端底 124.6）= 2.9/10.9/18.9 mm（浅档轻触/中档标准/深档大变形）；
#      戳穿窗口 26×14 向 -X 边开口（局部 x∈[-26,0]，y∈[-7,7]）；
#      压板锁孔 2×M3 自攻 (-12,±12)。
#    target_clamp：压板 34×30×4（局部 x∈[-26,8]）；窗口同尺寸开口；2×Ø3.4 过孔。
#      测试物（纸/铜箔/薄膜）夹于台面与压板之间，膜面悬空于窗口上方被尖端戳穿。
# ============================================================
STAND_CX = 64.0     # 支架名义装配中心 x（全局；底座锁亚克力底板）
STAND_LX = 14.0     # 立柱局部 x（单侧双柱 y=±12）
STAND_LEVELS = (116.0, 124.0, 132.0)   # 档位销孔 z（间隔 8mm→孔间壁 4.6mm；4mm 间隔壁仅 0.6mm 强度不足已废）→ 台面顶 127.5/135.5/143.5
WIN_X0, WIN_X1 = -26.0, 0.0            # 戳穿窗口（局部 x，向 -X 开口）
WIN_Y = 7.0                            # 窗口半宽 y
SCREW_XY = (-12.0, 12.0)               # 压板锁孔（局部）

def make_stand_frame():
    f = box(52, 40, 5).translate([-26, -20, 0])
    for sgn in (-1, 1):
        f = f + box(12, 10, 135).translate([STAND_LX-6, sgn*12-5, 5])   # 立柱顶 z=140
        for z in STAND_LEVELS:
            f = f - hole_y(STAND_LX, z, sgn*12-6, sgn*12+6, 1.7)       # Ø3.4 沿 Y
    for xx in (-22.0, 22.0):
        for yy in (-15.0, 15.0):
            f = f - hole_v(xx, yy, -1, 6, CLEAR_HOLE3/2)               # 4×M3 锁底板
    return f

def make_table():
    t = box(52, 40, 8).translate([-26, -20, 0])
    # 立柱滑槽（通槽，沿 X 推入装配）
    for sgn in (-1, 1):
        t = t - box(12.6, 10.6, 10).translate([STAND_LX-6.3, sgn*12-5.3, -1])
    # 戳穿窗口（向 -X 边开口）
    t = t - box(WIN_X1-WIN_X0+1, 2*WIN_Y, 10).translate([WIN_X0-0.5, -WIN_Y, -1])
    # 压板 M3 自攻底孔 ×2
    for yy in (-SCREW_XY[1], SCREW_XY[1]):
        t = t - hole_v(SCREW_XY[0], yy, 2, 8, 1.25)
    return t

def make_clamp():
    c = box(34, 30, 4).translate([-26, -15, 0])
    c = c - box(WIN_X1-WIN_X0+1, 2*WIN_Y, 6).translate([WIN_X0-0.5, -WIN_Y, -1])
    for yy in (-SCREW_XY[1], SCREW_XY[1]):
        c = c - hole_v(SCREW_XY[0], yy, -1, 5, CLEAR_HOLE3/2)          # M3×12+垫圈
    return c

# ============================================================
# 校验
# ============================================================
def check():
    frame = make_frame()

    def arm_at(theta_deg):
        a = math.radians(theta_deg)
        hub = cyl(HUB_W, HUB_D/2, cx=True).rotate([90, 0, 0])
        bar = box(ARM_W, ARM_T, ARM_LEN).rotate([a, 0, 0])
        tipc = cyl(ARM_T, ARM_W/2, cx=True).rotate([90, 0, 0]).translate(
            [ARM_LEN*math.sin(a), 0, ARM_LEN*math.cos(a)])
        tab = box(12, 4, 10).rotate([0, a, 0]).translate([0, 8, 10])
        return (hub + bar + tipc + tab).translate([0, 0, AXIS_HEIGHT])

    worst = 0.0
    for th in range(-45, 46, 5):
        v = intersect(arm_at(th), frame).volume()
        if v > 1.0:
            print("  摆杆干涉! θ=%+d° 体积=%.1f" % (th, v))
        worst = max(worst, v)
    print("摆杆(含耳板) ±45° 与门架最大干涉体积 = %.2f mm³（应≈0）" % worst)

    # 耳板间隙：耳板 y[8,12] vs 塔内侧 y=14 → 2mm；扭簧体 y[8,14] 宽 6
    print("耳板外缘 y=12 vs 塔内侧 y=14 → 间隙 2.0mm")
    print("扭簧体宽 ≤6 套轴 y[8,14]：轮毂端面 y=8 ↔ 塔内侧 y=14 正好 6mm 槽位")
    # 动腿行程：耳孔 r=15，θ=±45 → (±10.6, 85.6)；定腿在 (0,11,z[13,20])，两腿初始 180°
    print("动腿 ±45° 摆幅 90°，扭簧允许摆幅一般 ≤90°（选型注意）")

    # 孔道贯通检查（真实件局部系，make_arm 已 translate [11,0,8]）
    arm = make_arm()
    cx0 = HUB_D/2
    for nm, rr, px, py, z0, z1 in (("腱绳孔", 1.6, cx0, ARM_LEN, 4, 12),
                                   ("扭簧耳孔", 1.6, cx0, TAB_R, 15, 21),
                                   ("轴孔", SHAFT_HOLE/2, cx0, 0, 0, 16)):
        probe = cyl((z1-z0)+6, rr, cx=True).translate([px, py, (z0+z1)/2])
        L = (probe.volume() - intersect(probe, arm).volume()) / (math.pi*rr*rr)
        print("%-6s 贯通空腔 = %.1f mm（应≈%.0f）" % (nm, L, z1-z0))

if __name__ == "__main__":
    print("生成关节机构打印件（D19）→", OUT)
    save(make_frame(),   "joint_frame.stl")
    save(make_arm(),     "swing_arm.stl")
    save(make_pulley(),  "pulley.stl")
    print("\n=== 校验 ===")
    check()
    save(make_stand_frame(), "target_stand_frame.stl")
    save(make_table(),       "target_table.stl")
    save(make_clamp(),       "target_clamp.stl")
    # M9 校核：台面滑窗套立柱间隙、四角孔避开滑窗、戳穿孔与末端弧线覆盖
    sf, tb, cp = make_stand_frame(), make_table(), make_clamp()
    print("M9 台面顶高（档+3.5+8）= 127.5/135.5/143.5；θ=45° 尖端底 z=124.6 → 戳深 2.9/10.9/18.9mm")
    # M9 装配位干涉：摆杆扫掠 vs 支架（全局 x=STAND_CX 名义位，取最高档台面 135.5）
    sf = make_stand_frame().translate([STAND_CX, 0, 0])
    worst2 = 0.0
    for th in range(0, 46, 5):
        a = math.radians(th)
        hub = cyl(HUB_W, HUB_D/2, cx=True).rotate([90, 0, 0])
        bar = box(ARM_W, ARM_T, ARM_LEN).rotate([a, 0, 0])
        tipc = cyl(ARM_T, ARM_W/2, cx=True).rotate([90, 0, 0]).translate(
            [ARM_LEN*math.sin(a), 0, ARM_LEN*math.cos(a)])
        arm = (hub + bar + tipc).translate([0, 0, AXIS_HEIGHT])
        v = intersect(arm, sf).volume()
        if v > 1.0:
            print("  摆杆 vs 支架干涉! θ=%+d° 体积=%.1f" % (th, v))
        worst2 = max(worst2, v)
    print("摆杆 0–45° 与支架立柱最大干涉 = %.2f mm³（应≈0，尖端走窗口开口）" % worst2)
    print("完成：主机构 3 件 + M9 支架 3 件（共 6 个 STL，PETG）。")
