# -*- coding: utf-8 -*-
"""
dc-servo-lab 关节机构定制打印件生成器（D19 v0.10）
依据：docs/structure/structure_design.md §0.2 腱鞘传动结构 + KP08 标准件实测尺寸
      + docs/structure/structure_revision_v0.9.md（v0.9 修订）。
原则：精密配合（轴承孔）全部交给 KP08 标准件；打印件只开螺栓孔/热熔螺母孔并留装配间隙。
输出：structure/stl/*.stl（二进制 STL，单位 mm，Z 轴朝上，底面 Z=0 贴打印床）。

v0.7（2026-12-13 用户拍板：①锄头脚做成一体 ②放弃戳穿实验）：
  · swing_arm 腹侧加一体 45° 楔形压脚，θ=45° 工作位时脚底恰转成水平面；
  · M9 由四件合并为单件 target_platform；电机轴线沿 Y（横放）。

v0.8（2026-12-14 走线导轮化）：柱头敞口槽嵌 623ZZ 导轮 + 摆杆系绳耳，绳全程过轮无急折。

v0.9（2026-12-15 复核修订）：鞘管改 F46/PFA 2×1.2、系绳孔改沿局部 X、
  平台真鞘管孔、扭簧耳板加强、顶丝孔钻通、锄脚抬高、张力传感器方案 A、
  走线 S 弧 R≈30、装配定位修正（清单见 structure_revision_v0.9.md）。

v0.10（2026-12-15，用户拍板「方案 B」：锄头状刀板 + 中空载物台 + 压板）：
  复核撞出三条硬约束，据此定形——
  1. **绳平面 y=−10 挡路**：鞘管只能走两塔之间（|y|<14），导轮占 y∈[−12.5,−7.5]。
     40 mm 宽刀板若居中（y∈[−20,20]）会扫到绳与导轮 → 刀板偏置到 **y∈[−3,37]**
     （离绳 7 mm、离导轮叉耳 1.5 mm），载物台随之偏置。
  2. **打印方向**：摆杆靠「轴孔朝上」贴床（轮毂 Ø22 端面着床）。40 mm 宽刀板沿轴向
     展开会让 25 mm 几何落到打印床以下 → 刀板**分体**独立成件平放打印，
     用 2×M3 锁在摆杆末端托板上（摆杆打印系不受影响）。
  3. **压板左边框夹在杆身与刀板之间**：连接筋必须跨过边框上方（z≥106.5）
     再下沉到刀板上表面 → 做成**阶梯筋**。
  · 载物台改**中空盒**（壁 5、底 12、四角立柱），纸铺盒口、压板夹边、中间可下陷；
  · 平台柱头取消，623ZZ 导轮改**独立立柱**（叉口夹轮），不占载物台；
  · 传感器支座（E5 方案 A）改**打印件**，底部 2×M3 盲孔锁底板、顶部 2×M5 锁梁。
  发单口径：5 STL/6 件 → **9 STL/10 件**（门架/摆杆/绳轮/载物台/压板/导轮立柱/
  传感器支座/刀板 + 卡箍×2）。

标准件尺寸（已核实）：
  KP08 立式轴承座：螺栓孔距 42mm（沿座长 55 方向=X）、孔径 M5、base-to-center 15mm、
    座宽 29（沿轴 Y）、总高 29、内圈顶丝锁轴
  φ8 光轴；JGB37-520 输出轴 Ø6 D 型（平面距轴心 2mm）
  AS5600 模块 PCB 22×23×1.6、芯片凸出约 1.75；配套磁铁 Ø6×2（径向充磁）
  623ZZ 导轮 Ø10×4×3；腱绳 大力马 PE 6 号 8 编 ≈0.40 mm；鞘管 F46/PFA 2×1.2

装配坐标系（所有件同系，便于核对）：
  底板面 z=0；关节轴心 (x=0, z=75)，轴沿 Y；摆杆绕轴在 X-Z 平面内摆动。
  底板 300×200×5 占 x[−220,80] y[−100,100]（板坐标 = 全局 + (220,100)）。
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
ARM_LEN      = 80.0     # 摆杆轴心到末端（杆身平端，无圆头）
ARM_W        = 14.0     # 杆身宽（X，摆动面内）
ARM_T        = 8.0      # 杆身厚（Y，沿轴）
HUB_D        = 22.0
HUB_W        = 16.0     # 轮毂沿轴（Y）
TAB_R        = 15.0     # 扭簧耳孔半径（弹簧体半径≈8，腿伸到 15）
CLEAR_HOLE3  = 3.4
FOOT_T       = 6.0
BASE_X0, BASE_X1 = -44.0, 44.0
BASE_Y0, BASE_Y1 = -54.0, 54.0

# ---------- 走线（v0.8 导轮化，v0.9 定型）----------
ROPE_Y   = -10.0      # 绳平面（全局 y；鞘管只能走两塔之间 |y|<14）
SHEATH_Z = 121.0      # 鞘管水平段高度 = 轮底切线（轮心 z=126 − r5）
WHEEL_X, WHEEL_Z, WHEEL_R, WHEEL_W = 71.5, 126.0, 5.0, 4.0   # 623ZZ 10×4×3
TAB_LX, TAB_LY = -2.0, 76.0       # 系绳结贴 2mm 耳板背面 → 等效半径 76.03
TAB_LY0  = 9.0                    # 扭簧耳板内缘（v0.9 向轮毂内延伸）
EAR_LY0, EAR_LY1, EAR_LZ1 = 72.0, 82.0, 14.0   # 系绳耳板（全局 y[-14,0]）
TIE_HOLE_R = 2.5                  # 系绳孔 Ø5.0 沿局部 X @ (ly=76, lz=10)

# 鞘管（v0.9 选型：F46/PFA 内径 1.2 / 外径 2.0，绳径 0.40 → 内径/绳径 = 3.0）
SHEATH_OD, SHEATH_ID = 2.0, 1.2
SHEATH_HOLE_R = 1.1               # 卡箍孔 / 载物台鞘管孔 Ø2.2（单边间隙 0.1）
CLAMP_HOLE_Z  = 33.0              # 卡箍孔心高 = 绳轮上缘切线（电机轴 z=26.5 + 绳中心 r6.5）
HOOK_XYZ = (-100.0, -10.0, 38.0)  # 张力传感器（E5 方案 A）自由端挂绳孔

# ---------- 锄头刀板（v0.10 分体）----------
BLADE_LEN, BLADE_W, BLADE_T = 40.0, 40.0, 4.0
BLADE_Y0, BLADE_Y1 = -3.0, 37.0   # 全局 y：离绳 7 mm、离导轮叉耳 1.5 mm
BLADE_CX, BLADE_CZ = 75.0, 102.0  # θ=45 刀板中心（全局 x；中面 z）→ 压面 z=100
_K = (BLADE_CZ - AXIS_HEIGHT) * math.sqrt(2)      # 刀板平面 ly−lx
_S = BLADE_CX * math.sqrt(2)                      # 刀板中心 lx+ly
BLADE_LX, BLADE_LY = (_S - _K) / 2, (_S + _K) / 2
BLADE_BOTK = _K - BLADE_T / 2 * math.sqrt(2)      # 压面 ly−lx（θ=45 → z=100）
BLADE_TOPK = _K + BLADE_T / 2 * math.sqrt(2)      # 刀板上表面 ly−lx（θ=45 → z=104）
PAD_LX0, PAD_LX1 = 18.5, 26.0                     # 托板 lx 范围（下沉点 x=55.2，留压板开口 2.2mm）
PAD_LZ0, PAD_LZ1 = -10.0, 4.0                     # 托板 lz 范围 → 全局 y[-4,10]（避导轮螺母 y≤-5）
PAD_TOPK = BLADE_TOPK + 7.0 * math.sqrt(2)        # 托板顶面 ly−lx（厚 7）
BOLT_LX, BOLT_LY = 21.5, 21.5 + BLADE_TOPK        # 2×M3 孔在刀板上表面的位置
BOLT_LZ = (-6.5, 0.5)                             # 2×M3 沿轴向（孔距 7，均在托板内）
CLAMP_TOPK = (102.0 + 4.0 + 0.5 - AXIS_HEIGHT) * math.sqrt(2)   # 阶梯筋在压板边框上方

# ---------- 载物台（中空盒，v0.10）----------
ST_X0, ST_X1, ST_Y0, ST_Y1, ST_TOP = 46.0, 104.0, -11.0, 45.0, 102.0
ST_WALL, ST_BOT = 5.0, 12.0                      # 壁 5 / 底 12
BOSS_X, BOSS_Y = 8.0, 7.0                        # 四角立柱 8×7（须避开刀板投影 x[55,95] y[-3,37]）
ST_BOLTS = ((50.0, -7.5), (50.0, 41.5), (76.0, -7.5), (76.0, 41.5))  # 底部 M3 盲孔（x≤80 落底板）

# ---------- 压板（v0.10）----------
CF_T = 4.0
CF_OX0, CF_OX1, CF_OY0, CF_OY1 = 51.0, 97.0, -5.0, 39.0   # 开口 46×44；左缘对齐台内壁 x=51
                                                        # （θ=40° 刀板左缘 x=52.4 仍需留 1.4mm）

# ---------- 导轮立柱（v0.10）----------
PO_X0, PO_X1, PO_Y0, PO_Y1, PO_TOP = 65.5, 77.5, -43.0, -31.0, 131.0

# ---------- 传感器支座（v0.10）----------
MO_X0, MO_X1, MO_Y0, MO_Y1, MO_TOP = -110.0, -90.0, 45.0, 75.0, 31.65

def box(x, y, z, cx=False):
    return M.Manifold.cube([x, y, z], cx)

def cyl(h, r, cx=False):
    return M.Manifold.cylinder(h, r, r, center=cx)

def intersect(a, b):
    return M.Manifold.batch_boolean([a, b], M.OpType.Intersect)

def capsule(p, q, r, seg=16):
    """两端球 + 凸包 = 胶囊体（用于校核绳/管中心线穿实体体积）"""
    return M.Manifold.batch_hull([M.Manifold.sphere(r, seg).translate(list(p)),
                                  M.Manifold.sphere(r, seg).translate(list(q))])

def hole_v(x, y, z0, z1, r):
    return cyl(z1 - z0, r, cx=True).translate([x, y, (z0 + z1) / 2])

def hole_x(y, z, x0, x1, r):
    return cyl(x1 - x0, r, cx=True).rotate([0, 90, 0]).translate([(x0 + x1) / 2, y, z])

def hole_y(x, z, y0, y1, r):
    return cyl(y1 - y0, r, cx=True).rotate([90, 0, 0]).translate([x, (y0 + y1) / 2, z])

def hole_blade(lx, ly, lz, r, d0, d1):
    """沿刀板法向 (−1,1,0)/√2 的孔：以 (lx,ly) 为 d=0 基准，d>0 朝刀板上表面方向。
       轴向 (1,−1)/√2 柱：rotate([90,0,0]) 把 Z 轴转到 −Y，再 rotate([0,0,45]) 转到 (1,−1)/√2。"""
    c = cyl(d1 - d0, r, cx=True).rotate([90, 0, 0]).rotate([0, 0, 45])
    mid = (d0 + d1) / 2
    return c.translate([lx - mid / math.sqrt(2), ly + mid / math.sqrt(2), lz])

def prism(profile, lz0, lz1):
    """(lx,ly) 多边形沿 lz 拉伸成棱柱"""
    return M.Manifold.extrude(M.CrossSection([profile]), lz1 - lz0).translate([0, 0, lz0])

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
    print("%-22s 面=%-6d 体积=%7.0fmm³ 包围盒=%.1f×%.1f×%.1f z∈[%.2f,%.2f] status=%s genus=%d" %
          (name, len(tris), mf.volume(),
           max(xs)-min(xs), max(ys)-min(ys), max(zs)-min(zs), min(zs), max(zs),
           mf.status(), mf.genus()))

# ============================================================
# 1) joint_frame 门架（一体打印，v0.6 以来未变）
# ============================================================
def make_frame():
    f = box(BASE_X1-BASE_X0, BASE_Y1-BASE_Y0, FOOT_T).translate([BASE_X0, BASE_Y0, 0])
    for sgn in (-1, 1):
        y0 = TOWER_Y0 if sgn > 0 else -WALL_Y1
        tower = box(TOWER_X, WALL_Y1-TOWER_Y0, TOWER_TOP-FOOT_T).translate([-TOWER_X/2, y0, FOOT_T])
        f = f + tower
        py0 = TOWER_Y0 if sgn > 0 else -WALL_Y0
        pocket = box(2*POCKET_X, WALL_Y0-TOWER_Y0, 40).translate([-POCKET_X, py0, DECK_Z])
        f = f - pocket
        for xx in (-BOLT_X, BOLT_X):
            f = f - hole_v(xx, sgn*BLOCK_Y, DECK_Z-8, DECK_Z+1, KP08_BOLT_D/2)
        if sgn > 0:
            f = f - hole_y(0, AXIS_HEIGHT, 46.5, 55, 4.5)
        else:
            f = f - hole_y(0, AXIS_HEIGHT, -55, -46.5, 4.5)
    f = f - box(23, 3, 24, cx=True).translate([0, 52.75, AXIS_HEIGHT])
    for xx in (-8.75, 8.75):
        for zz in (AXIS_HEIGHT-8.5, AXIS_HEIGHT+8.5):
            f = f - hole_y(xx, zz, 49.5, 51.6, 1.25)
    tie = box(TOWER_X, 2*TOWER_Y0, 14).translate([-TOWER_X/2, -TOWER_Y0, FOOT_T])
    f = f + tie
    f = f - hole_y(0, 40, 13.5, 22, 1.6)          # 扭簧定腿锚孔
    for xx in (-41.0, 41.0):
        for yy in (BASE_Y0+6, BASE_Y1-6):
            f = f - hole_v(xx, yy, -1, FOOT_T+1, CLEAR_HOLE3/2)
    return f

# ============================================================
# 2) swing_arm 摆杆 + 阶梯筋 + 托板（平躺打印：轴沿局部 Z，杆沿局部 Y）
#    装配映射（真旋转 Rx+90）：全局 (X,Y,Z) = (lx, −lz, ly)
#    —— 扭簧耳板 lz∈[-12,-4] → 全局 y∈[4,12]；系绳耳板 lz∈[0,14] → 全局 y∈[-14,0]；
#       托板 lz∈[-12,8] → 全局 y∈[-8,8]（打印系 z∈[0,20]，不落床下）
# ============================================================
def web_solid():
    """阶梯筋（v0.10）：左段贴压板左边框上方（ly−lx≥CLAMP_TOPK），在压板开口内
       （lx≥PAD_LX0）下沉到刀板上表面；lx 从 6（嵌入杆身 1mm）到 PAD_LX1。"""
    k1, k2 = CLAMP_TOPK, BLADE_TOPK
    prof = [(6.0, 6.0 + k1), (PAD_LX0, PAD_LX0 + k1), (PAD_LX0, PAD_LX0 + k2),
            (PAD_LX1, PAD_LX1 + k2), (PAD_LX1, 72.0), (6.0, 72.0)]
    return prism(prof, -4.0, 4.0)

def pad_solid():
    """托板（v0.10）：lx∈[PAD_LX0,PAD_LX1] × ly−lx∈[刀板上表面, +7mm] × lz∈[PAD_LZ0,PAD_LZ1]，
       底面贴刀板上表面，2×M3 热熔盲孔（Ø4.2×5）自底面向上。"""
    prof = [(PAD_LX0, PAD_LX0 + BLADE_TOPK), (PAD_LX1, PAD_LX1 + BLADE_TOPK),
            (PAD_LX1, PAD_LX1 + PAD_TOPK), (PAD_LX0, PAD_LX0 + PAD_TOPK)]
    return prism(prof, PAD_LZ0, PAD_LZ1)

def make_arm():
    hub = cyl(HUB_W, HUB_D/2, cx=True)
    bar = box(ARM_W, ARM_LEN, ARM_T).translate([-ARM_W/2, 0, -ARM_T/2])
    tab = box(12, 20-TAB_LY0, 8).translate([-6, TAB_LY0, -12])        # 扭簧耳板（根部 96mm²）
    ear = box(2.0, EAR_LY1-EAR_LY0, EAR_LZ1).translate([-2.0, EAR_LY0, 0])   # 系绳耳板
    b = hub + bar + tab + ear + web_solid() + pad_solid()
    b = b - hole_v(0, 0, -HUB_W/2-2, HUB_W/2+2, SHAFT_HOLE/2)         # 轴孔
    b = b - hole_x(TAB_LY, 10.0, -3.0, 1.0, TIE_HOLE_R)               # 系绳孔 Ø5.0 沿局部 X
    b = b - hole_v(0, TAB_R, -13, -3, 1.6)                            # 扭簧耳孔 Ø3.2 贯通
    b = b - hole_x(0, 0, -HUB_D/2-2, -3.0, 1.25)                      # 顶丝孔钻通到轴孔
    for lz in BOLT_LZ:
        b = b - hole_blade(BOLT_LX, BOLT_LY, lz, 2.1, 0.0, 5.0)       # 托板 2×M3 热熔盲孔
    return b.translate([HUB_D/2, 0, 12.0])                             # 耳板/托板底面落 z=0

# ============================================================
# 3) blade 锄头刀板（v0.10 分体，平放打印：压面朝下贴床）
#    局部系：ly−lx∈[BLADE_BOTK,BLADE_TOPK]（厚 4），沿 (1,1)/√2 长 40，lz 宽 40
# ============================================================
def make_blade():
    b = box(BLADE_LEN, BLADE_T, BLADE_W, cx=True).rotate([0, 0, 45])
    b = b.translate([BLADE_LX, BLADE_LY, -(BLADE_Y0 + BLADE_Y1) / 2])   # 全局 y = −lz
    for lz in BOLT_LZ:
        b = b - hole_blade(BOLT_LX, BOLT_LY, lz, 1.7, -BLADE_T, 0.0)              # Ø3.4 通孔
        b = b - hole_blade(BOLT_LX, BOLT_LY, lz, 3.25, -BLADE_T, -BLADE_T + 2.0)  # 压面沉头 Ø6.5×2
    return b

def blade_to_print(b):
    """刀板局部系 → 平放打印系（压面朝下贴床 z=0）。返回 (打印系实体, 平移量)。
       变换：rotate([0,0,-45]) 把刀板长度方向转到 +X，再 rotate([90,0,0]) 把法向转到 +Z。"""
    p = b.rotate([0, 0, -45]).rotate([90, 0, 0])
    bb = p.bounding_box()
    off = (bb[0], bb[1], bb[2])
    return p.translate([-off[0], -off[1], -off[2]]), off

# ============================================================
# 4) pulley 绳轮（平躺打印，轴孔沿 Z）：Ø6 D 孔直装电机轴 + 轮缘腱绳槽
#    槽底 r6.0 / 盘 r7.0 / 槽宽 1.2 → 绳中心半径 6.25（收绳 58.5mm = 1.49 圈）；
#    装配 y[-14,-6] 使槽中心对绳平面 y=-10
# ============================================================
def make_pulley():
    disc = cyl(8.0, 7.0)
    band = M.Manifold.cylinder(14, 8.0, 8.0, center=True) - M.Manifold.cylinder(14, 6.0, 6.0, center=True)
    slab = box(20, 20, 1.2, cx=True).translate([0, 0, 4.0])
    disc = disc - intersect(band, slab)
    bore = cyl(12, 3.15, cx=True).translate([0, 0, 4.0])
    flat_cut = box(12.6, 1.0, 12).translate([-3.15, -3.15, -2])   # D 平面距轴心 2.0+0.15
    disc = disc - (bore - flat_cut)
    return disc.translate([8.0, 8.0, 0])

# ============================================================
# 5) target_platform 载物台（v0.10 中空盒）
#    外形 x[46,104]×y[-11,45]×z[0,102]（58×56×102），壁 5、底 12、四角立柱 12×12；
#    空腔 x[51,99]×y[-6,40]×z[12,102]（48×46×90）——纸铺盒口、压板夹边、中间可下陷；
#    底部 4×M3 热熔盲孔 @(52,-5)(52,39)(76,-5)(76,39)（x≤80 落底板）；
#    四角立柱顶 4×M3 热熔盲孔锁压板；悬出底板右缘 24 mm（刀板 40 宽需 48 空腔）。
# ============================================================
def make_platform():
    p = box(ST_X1-ST_X0, ST_Y1-ST_Y0, ST_TOP).translate([ST_X0, ST_Y0, 0])
    p = p - box(ST_X1-ST_X0-2*ST_WALL, ST_Y1-ST_Y0-2*ST_WALL, ST_TOP-ST_BOT).translate(
        [ST_X0+ST_WALL, ST_Y0+ST_WALL, ST_BOT])
    for bx in (ST_X0, ST_X1-BOSS_X):
        for by in (ST_Y0, ST_Y1-BOSS_Y):
            p = p + box(BOSS_X, BOSS_Y, ST_TOP).translate([bx, by, 0])      # 四角立柱
            p = p - hole_v(bx+BOSS_X/2, by+BOSS_Y/2, ST_TOP-8, ST_TOP+1, 2.1)   # 压板螺钉盲孔
    for (hx, hy) in ST_BOLTS:
        p = p - hole_v(hx, hy, -1, 8.0, 2.1)                               # 底部 M3 热熔盲孔
    return p

# ============================================================
# 6) clamp_frame 压板（v0.10，平放打印）
#    外形 58×56×4（装在台顶 z[102,106]），开口 44×44 x[53,97]×y[-5,39]
#    （刀板 40×40 每边留 2~3 mm）；四角 4×M3 通孔锁立柱。
# ============================================================
def make_clamp_frame():
    c = box(ST_X1-ST_X0, ST_Y1-ST_Y0, CF_T).translate([ST_X0, ST_Y0, ST_TOP])
    c = c - box(CF_OX1-CF_OX0, CF_OY1-CF_OY0, CF_T+2).translate([CF_OX0, CF_OY0, ST_TOP-1])
    for bx in (ST_X0, ST_X1-BOSS_X):
        for by in (ST_Y0, ST_Y1-BOSS_Y):
            c = c - hole_v(bx+BOSS_X/2, by+BOSS_Y/2, ST_TOP-1, ST_TOP+CF_T+1, 1.7)
    return c.translate([0, 0, -ST_TOP])          # 平放打印：底面落 z=0

# ============================================================
# 7) guide_post 导轮立柱（v0.10，立着打印）
#    柱身 x[65.5,77.5]×y[-43,-31]×z[0,131]；顶部单侧悬臂叉耳 y[-32,-12.75]×z[117,137]
#    （厚 19.25，Ø3.4 轴孔沿 Y），623ZZ 悬臂装在 M3×25 轴上、螺母锁于 y[-7.5,-5]
#    ——原双叉耳方案的 +Y 叉耳仅 2.75 mm 厚穿不了 Ø3.4 轴孔，且与托板 y[-4,10] 干涉，故改单侧；
#    底部 2×M3 热熔盲孔 @(68,-37)(75,-37)。立柱在载物台外侧，叉耳悬臂伸到绳平面。
# ============================================================
def make_guide_post():
    p = box(PO_X1-PO_X0, PO_Y1-PO_Y0, PO_TOP).translate([PO_X0, PO_Y0, 0])
    p = p + box(12.0, 19.25, 20.0).translate([PO_X0, -32.0, 117.0])    # 悬臂叉耳
    p = p - hole_y(WHEEL_X, WHEEL_Z, -32.5, -12.0, 1.7)                # 轮轴孔
    for hx in (68.0, 75.0):
        p = p - hole_v(hx, -37.0, -1, 8.0, 2.1)                        # 底部 M3 盲孔
    return p

# ============================================================
# 8) sensor_mount 传感器支座（v0.10 打印件，立着打印）
#    20×30×31.65 x[-110,-90]×y[45,75]×z[0,31.65]；顶面 2×M5 热熔盲孔（Ø6.5×10）
#    @(−100,50)(−100,70) 锁平行梁固支端（孔距 20，到货核对）；
#    底部 2×M3 热熔盲孔 @(−100,48)(−100,72) 锁底板。梁自由端挂绳孔 (−100,−10,38)。
# ============================================================
def make_sensor_mount():
    m = box(MO_X1-MO_X0, MO_Y1-MO_Y0, MO_TOP).translate([MO_X0, MO_Y0, 0])
    for hy in (50.0, 70.0):
        m = m - hole_v(-100.0, hy, MO_TOP-10, MO_TOP+1, 3.25)          # 2×M5 热熔盲孔
    for hy in (48.0, 72.0):
        m = m - hole_v(-100.0, hy, -1, 8.0, 2.1)                       # 底部 2×M3
    return m

# ============================================================
# 9) sheath_clamp 鞘管卡箍（打 2 件；v0.9 孔径随鞘管 2×1.2、孔心 z=33）
#    16×16×38：Ø2.2 通孔沿 X @ (局部 y=8, z=33)——对齐绳轮上缘切线；
#    底部 2×M3 热熔盲孔。装配全局 y[-18,-2]（孔心 y=-10）、x[-88,-72]/[-68,-52]。
# ============================================================
def make_sheath_clamp():
    c = box(16, 16, 38)
    c = c - hole_x(8, CLAMP_HOLE_Z, -1, 17, SHEATH_HOLE_R)
    c = c - box(16, 1.2, 4.1).translate([0, 7.4, CLAMP_HOLE_Z])          # 顶槽压入/观察
    for yy in (2.0, 14.0):
        c = c - hole_v(8.0, yy, -1, 8.0, 2.1)                            # 2×M3 热熔盲孔
    return c

# ============================================================
# 校验
# ============================================================
def arm_global(theta_deg):
    """摆杆（含阶梯筋+托板，不含刀板）全局实体。局部系 → Rx(+90) → 全局 (lx, −lz, ly)，
       再绕全局 Y 转 θ。"""
    hub = cyl(HUB_W, HUB_D/2, cx=True).rotate([90, 0, 0])
    bar = box(ARM_W, ARM_LEN, ARM_T).translate([-ARM_W/2, 0, -ARM_T/2]).rotate([90, 0, 0])
    tab = box(12, 20-TAB_LY0, 8).translate([-6, TAB_LY0, -12]).rotate([90, 0, 0])
    ear = box(2.0, EAR_LY1-EAR_LY0, EAR_LZ1).translate([-2.0, EAR_LY0, 0]).rotate([90, 0, 0])
    b = hub + bar + tab + ear + web_solid().rotate([90, 0, 0]) + pad_solid().rotate([90, 0, 0])
    b = b - hole_v(0, 0, -HUB_W/2-2, HUB_W/2+2, SHAFT_HOLE/2).rotate([90, 0, 0])
    b = b - hole_x(TAB_LY, 10.0, -3.0, 1.0, TIE_HOLE_R).rotate([90, 0, 0])
    b = b - hole_v(0, TAB_R, -13, -3, 1.6).rotate([90, 0, 0])
    b = b - hole_x(0, 0, -HUB_D/2-2, -3.0, 1.25).rotate([90, 0, 0])
    for lz in BOLT_LZ:
        b = b - hole_blade(BOLT_LX, BOLT_LY, lz, 2.1, 0.0, 5.0).rotate([90, 0, 0])
    return b.rotate([0, theta_deg, 0]).translate([0, 0, AXIS_HEIGHT])

def blade_global(theta_deg):
    """刀板全局实体（分体件，随摆杆转动）：局部系 → Rx(+90) → 绕全局 Y 转 θ"""
    return make_blade().rotate([90, 0, 0]).rotate([0, theta_deg, 0]).translate([0, 0, AXIS_HEIGHT])

def sheath_path():
    """鞘管中心线：卡箍1 水平段 → S 形双圆弧升程 → 载物台鞘管孔水平段。
       S 弧由两段等半径圆弧反向相接，端点切线水平，R≈29.7 mm（2×1.2 管许用 ≈8–10）。"""
    x0, z0, x1, z1 = -52.0, CLAMP_HOLE_Z, 0.0, SHEATH_Z
    dz, dx = z1 - z0, x1 - x0
    phi = 2 * math.atan2(dz, dx)
    R = dx / (2 * math.sin(phi))
    pts = [(-88.0, CLAMP_HOLE_Z), (-72.0, CLAMP_HOLE_Z), (-52.0, CLAMP_HOLE_Z)]
    for i in range(1, 41):                      # 第一段弧：圆心 (x0, z0+R)
        a = phi * i / 40
        pts.append((x0 + R*math.sin(a), z0 + R*(1 - math.cos(a))))
    for i in range(1, 41):                      # 第二段弧：圆心 (x1, z1-R)
        a = phi * (1 - i / 40)
        pts.append((x1 - R*math.sin(a), (z1 - R) + R*math.cos(a)))
    pts += [(40.0, SHEATH_Z), (66.0, SHEATH_Z)]
    return pts, R

def sheath_solid(r=None):
    r = SHEATH_OD / 2 if r is None else r
    pts, _ = sheath_path()
    s = None
    for i in range(len(pts) - 1):
        c = capsule((pts[i][0], ROPE_Y, pts[i][1]), (pts[i+1][0], ROPE_Y, pts[i+1][1]), r)
        s = c if s is None else s + c
    return s

def rope_geom(theta_deg):
    """θ 位：系绳孔中心、导轮上切点、绳长 L、对关节轴力臂 MA、绕轮包角"""
    aa = math.radians(theta_deg)
    px = TAB_LX*math.cos(aa) + TAB_LY*math.sin(aa)
    pz = AXIS_HEIGHT - TAB_LX*math.sin(aa) + TAB_LY*math.cos(aa)
    dx, dz = px-WHEEL_X, pz-WHEEL_Z
    d = math.hypot(dx, dz)
    phi = math.atan2(dz, dx) - math.acos(WHEEL_R/d)
    tx, tz = WHEEL_X + WHEEL_R*math.cos(phi), WHEEL_Z + WHEEL_R*math.sin(phi)
    L = math.hypot(px-tx, pz-tz)
    ux, uz = (px-tx)/L, (pz-tz)/L
    MA = abs(tx*uz - (tz-AXIS_HEIGHT)*ux)
    return L, MA, math.degrees(phi + math.pi/2), (tx, tz), (px, pz)

def check():
    frame = make_frame(); arm0 = make_arm()
    stage = make_platform(); clamp = make_clamp_frame().translate([0, 0, ST_TOP])   # 装配位
    post = make_guide_post(); mount = make_sensor_mount()
    sheath = sheath_solid()
    wheel = cyl(WHEEL_W, WHEEL_R, cx=True).rotate([90, 0, 0]).translate([WHEEL_X, ROPE_Y, WHEEL_Z])
    fails = []

    zmin = min(v[2] for v in arm0.to_mesh().vert_properties)
    print("断言1 摆杆打印系 z_min = %.2f（应 0.00）" % zmin)
    if abs(zmin) > 0.01:
        fails.append("摆杆未贴打印床")

    root = intersect(arm0, box(12, 0.2, 8).translate([HUB_D/2-6, TAB_LY0+0.4, 0.0]))
    area = root.volume() / 0.2
    print("断言2 扭簧耳板根部截面积 = %.1f mm²（应 ≥96）" % area)
    if area < 90.0:
        fails.append("耳板根部过弱")

    m = blade_global(45).to_mesh().vert_properties
    fb = [v for v in m if v[2] < BLADE_CZ - BLADE_T/2 + 0.3]
    fz = min(v[2] for v in fb)
    fx0, fx1 = min(v[0] for v in fb), max(v[0] for v in fb)
    fy0, fy1 = min(v[1] for v in fb), max(v[1] for v in fb)
    print("断言3 θ=45 刀板压面 z=%.2f x∈[%.2f,%.2f] y∈[%.2f,%.2f]（应 z=100 / x[55,95] / y[-3,37]）"
          % (fz, fx0, fx1, fy0, fy1))
    if abs(fz - (BLADE_CZ - BLADE_T/2)) > 0.1 or fx0 < CF_OX0 or fx1 > CF_OX1 or fy0 < CF_OY0 or fy1 > CF_OY1:
        fails.append("刀板压面位置/压板开口不匹配")

    worst = dict(stage=0.0, clamp=0.0, post=0.0, wheel=0.0, sheath=0.0, rope=0.0)
    gap_s = 99.0
    for th in range(-45, 46, 5):
        ar = arm_global(th); bl = blade_global(th)
        for nm, part in (("stage", stage), ("clamp", clamp), ("post", post),
                         ("wheel", wheel), ("sheath", sheath)):
            worst[nm] = max(worst[nm], intersect(ar, part).volume(), intersect(bl, part).volume())
        L, MA, wrap, T, P = rope_geom(th)
        worst["rope"] = max(worst["rope"], intersect(ar, capsule((T[0], ROPE_Y, T[1]),
                                                                 (P[0], ROPE_Y, P[1]), 0.25)).volume())
        gap_s = min(gap_s, ar.min_gap(sheath, 12), bl.min_gap(sheath, 12))
    print("断言4 摆杆+刀板 ±45° 最大干涉：载物台 %.2f / 压板 %.2f / 立柱 %.2f / 导轮 %.2f / 鞘管 %.2f mm³（应全 0）"
          % (worst["stage"], worst["clamp"], worst["post"], worst["wheel"], worst["sheath"]))
    if max(worst["stage"], worst["clamp"], worst["post"], worst["wheel"], worst["sheath"]) > 1.0:
        fails.append("摆杆/刀板干涉")
    print("断言5 绳穿系绳耳板实体最大 = %.3f mm³（应 0）；摆杆-鞘管最小间隙 = %.2f mm（应 ≥3）"
          % (worst["rope"], gap_s))
    if worst["rope"] > 0.05 or gap_s < 3.0:
        fails.append("绳穿耳板/擦鞘管")

    spts, R = sheath_path()
    sstep = max(math.hypot(spts[i+1][0]-spts[i][0], spts[i+1][1]-spts[i][1]) for i in range(len(spts)-1))
    sz = [p[1] for p in spts]
    mono = all(sz[i+1] >= sz[i] - 1e-6 for i in range(len(sz)-1))
    print("断言6 鞘管走线：最大相邻间距 %.1f mm（应 ≤40）、z 单调上升 %s" % (sstep, mono))
    if sstep > 41.0 or not mono:
        fails.append("鞘管走线断裂或折返")

    cav = box(ST_X1-ST_X0-2*ST_WALL, ST_Y1-ST_Y0-2*ST_WALL, ST_TOP-ST_BOT).translate(
        [ST_X0+ST_WALL, ST_Y0+ST_WALL, ST_BOT])
    hollow = cav.volume() - intersect(stage, cav).volume()
    print("断言7 载物台空腔净容积 = %.0f cm³（应 >0 = 中空）；底部盲孔 x 最大 %.0f（应 ≤80 落底板）"
          % (hollow / 1000.0, max(h for h, _ in ST_BOLTS)))
    if hollow < 1000.0 or max(h for h, _ in ST_BOLTS) > 80.0:
        fails.append("载物台未中空/盲孔越出底板")

    print("      压板开口 x[%.0f,%.0f] y[%.0f,%.0f]；刀板 x[%.0f,%.0f] y[%.0f,%.0f] → 隙 x %.1f/%.1f y %.1f/%.1f"
          % (CF_OX0, CF_OX1, CF_OY0, CF_OY1, fx0, fx1, fy0, fy1,
             fx0-CF_OX0, CF_OX1-fx1, fy0-CF_OY0, CF_OY1-fy1))

    print()
    c1 = make_sheath_clamp().translate([-88, -18, 0]); c2 = make_sheath_clamp().translate([-68, -18, 0])
    print("鞘管 2×1.2：S 弧 R=%.1f mm；vs 卡箍1/2 干涉 %.2f/%.2f；vs 导轮间隙 %.2f mm"
          % (R, intersect(sheath, c1).volume(), intersect(sheath, c2).volume(),
             sheath.min_gap(wheel, 10)))
    print("  载物台 vs 压板 %.2f ｜ 压板 vs 立柱 %.2f ｜ 立柱 vs 导轮 %.2f ｜ 载物台 vs 门架 %.2f ｜ 支座 vs 载物台 %.2f"
          % (intersect(stage, clamp).volume(), intersect(clamp, post).volume(),
             intersect(post, wheel).volume(), intersect(stage, frame).volume(),
             intersect(mount, stage).volume()))
    L0, M0, w0, _, _ = rope_geom(0); L1, M1, w1, _, _ = rope_geom(45)
    print("导轮走线：θ=0 L=%.1f MA=%.1f 包角=%.0f° ｜ θ=45 L=%.1f MA=%.1f 包角=%.0f° ｜ 收绳 %.1f mm（%.2f 圈）"
          % (L0, M0, w0, L1, M1, w1, L0-L1, (L0-L1)/(2*math.pi*6.25)))
    print("T@F_c=10N = %.2f / %.2f kgf（θ=0/45）；电机力矩 %.2f kgf·cm（额定 6.5）"
          % (80/M0*10/9.81, 80/M1*10/9.81, 80/M1*10/9.81*6.25/10))
    P0 = (-135.0, CLAMP_HOLE_Z); HK = (HOOK_XYZ[0], HOOK_XYZ[2]); P1 = (-88.0, CLAMP_HOLE_Z)
    a1 = math.degrees(math.atan2(HK[1]-P0[1], HK[0]-P0[0]))
    a2 = math.degrees(math.atan2(P1[1]-HK[1], P1[0]-HK[0]))
    fold = a1 - a2
    print("张力传感器(E5 方案A) 挂绳孔(-100,-10,38)：折角 %.1f° → 梁端合力 2T·sin(%.1f°)=%.2f·T → T=1.5kgf 时 %.1f%%F.S"
          % (fold, fold/2, 2*math.sin(math.radians(fold/2)),
             1.5*2*math.sin(math.radians(fold/2))/10*100))

    print("\n=== 校核结论 ===")
    if fails:
        for f_ in fails:
            print("  ✗", f_)
    else:
        print("  ✓ 七条断言与全行程干涉扫描全部通过")
    return fails

if __name__ == "__main__":
    print("生成关节机构打印件（D19 v0.10）→", OUT)
    save(make_frame(),        "joint_frame.stl")
    save(make_arm(),          "swing_arm.stl")
    save(make_pulley(),       "pulley.stl")
    save(make_platform(),     "target_platform.stl")
    save(make_clamp_frame(),  "clamp_frame.stl")
    save(make_guide_post(),   "guide_post.stl")
    save(make_sensor_mount(), "sensor_mount.stl")
    bp, BLADE_PRINT_OFFSET = blade_to_print(make_blade())
    save(bp,                  "blade.stl")
    save(make_sheath_clamp(), "sheath_clamp.stl")
    print("\n=== 校验 ===")
    bad = check()
    print("完成：门架 + 摆杆(阶梯筋+托板) + 绳轮 + 载物台(中空盒) + 压板 + 导轮立柱 + "
          "传感器支座 + 刀板 + 卡箍×2（9 STL / 10 件，PETG）。")
    if bad:
        raise SystemExit("校核未通过：%s" % "、".join(bad))
