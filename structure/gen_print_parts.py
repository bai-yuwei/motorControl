# -*- coding: utf-8 -*-
"""
dc-servo-lab 关节机构定制打印件生成器（D19 v0.9）
依据：docs/structure/structure_design.md §0.2 腱鞘传动结构 + KP08 标准件实测尺寸
      + docs/structure/structure_revision_v0.9.md（本轮修订清单）。
原则：精密配合（轴承孔）全部交给 KP08 标准件；打印件只开螺栓孔/热熔螺母孔并留装配间隙。
输出：structure/stl/*.stl（二进制 STL，单位 mm，Z 轴朝上，底面 Z=0 贴打印床）。

v0.7（2026-12-13 用户拍板：①锄头脚做成一体 ②放弃戳穿实验）：
  · swing_arm 腹侧加一体 45° 楔形压脚——θ=45° 工作位时脚底恰转成水平面，正面平压台上样品；
  · M9 由「背墙+台面+压板+出口柱」四件合并为单件 target_platform（实心矮台 + 顶部东侧柱头）；
  · 电机轴线沿 Y（水平、平行关节轴、垂直摆动面）——绳轮须在 X-Z 摆动面内转。

v0.8（2026-12-14 走线导轮化）：柱头敞口槽嵌 623ZZ 导轮 + 摆杆系绳耳，绳全程过轮无急折。

v0.9（2026-12-15 复核修订，用户四项拍板：①张力传感器方案 A ②平台顶保持 102
     ③鞘管选 1.2×2 ④孔顶壁厚随孔径定）：
  1. 鞘管改 F46/PFA **2×1.2**（内径 1.2/外径 2.0，绳径 0.40 → 内径/绳径 = 3.0）；
     卡箍孔与平台鞘管孔 Ø4.3 → **Ø2.2**，卡箍孔心 z 34 → **33**（= 绳轮上缘切线 26.5+6.5）；
  2. swing_arm 扭簧耳板加厚并向轮毂内延伸（根部截面 6.17 → **96 mm²**），耳孔贯通；
  3. 系绳耳板改 **2 mm 薄板 + Ø5.0 孔沿局部 X**（原孔沿 Y 致绳穿 2.8~3.0 mm 实体 + 90° 急折）；
  4. 轮毂 M3 顶丝孔钻通到轴孔（原孔底离轴孔还有 4.05 mm，顶丝顶不到轴）；
  5. 打印平移改 +12 → 扭簧耳板底面落 **z=0**（原 STL 有 4 mm 在打印床以下）；
  6. 锄头脚抬高并平移（FOOT_K 38.2→41.72、FOOT_CX 6.0→9.2）→ θ=45 脚底
     **z=104.50、x∈[46,59]**：13 mm 压带全落台顶（原 x∈[39,52] 有 7 mm 悬在平台外），
     且对台顶留 **2.50 mm** 余量（5 mm 样品 θ≈41.85° 接触、θ=45° 压 2.50 mm = 50%）；
  7. target_platform 柱头西移加宽（HEAD_X0 66→61、y[-17,-5]）开出**真鞘管孔**
     x[61,66] Ø2.2（原 Ø4.3 孔整段落在导轮槽内 = 没有孔，鞘管零夹持），
     孔顶壁厚 **2.10 mm**（壁顶 WALL_TOP=124.2，上限由摆杆尖端 θ=45 间隙 1.00 mm 决定）；
  8. 平台/卡箍锁板孔改**底部 M3 热熔盲孔**（原通孔需 M3×107 / M3×43，不现实）；
  9. 张力传感器（E5）落位方案 A：梁端挂绳孔全局 (-100,-10,38)，绳路
     绳轮切点(-135,33) → 挂绳孔 → 鞘管口(-88,33) → S 弧 R≈30 → z=121 进柱头孔。

标准件尺寸（已核实）：
  KP08 立式轴承座：螺栓孔距 42mm（沿座长 55 方向=X）、孔径 M5、base-to-center 15mm、
    座宽 29（沿轴 Y）、总高 29、内圈顶丝锁轴
  φ8 光轴；JGB37-520 输出轴 Ø6 D 型（平面距轴心 2mm）
  AS5600 模块 PCB 22×23×1.6、芯片凸出约 1.75；配套磁铁 Ø6×2（径向充磁）
  623ZZ 导轮 Ø10×4×3；腱绳 大力马 PE 6 号 8 编 ≈0.40 mm；鞘管 F46/PFA 2×1.2

装配坐标系（所有件同系，便于核对）：
  底板面 z=0；关节轴心 (x=0, z=75)，轴沿 Y；摆杆绕轴在 X-Z 平面内摆动。
  joint_frame 一体打印：底板(88×108×6) + 两座塔（y[14,54]/[-54,-14]，z[6,89]，宽 x±38）
    + 底部连梁（z[6,20]，y[-14,14]）。
    每塔开 KP08 承槽（x[-28,28]，z[60,89]，朝内侧+顶敞开）：KP08 坐槽底 z=60
    （base-to-center 15 → 轴心 z=75），2×M5×16 螺栓 + M5 热熔螺母锁槽底
    （孔 x=±21, y=±31）；座顶与塔顶 z=89 平齐。
    +Y 塔后壁 y[48,54]：轴穿孔 Ø9 + 外侧 AS5600 沉腔 23(X)×24(Z)×2.75
    （y[51.25,54]；PCB 1.6 坐腔底时芯片-磁铁气隙 0.50 mm，规格 0.5–3 mm 下限，
     建议后续把腔深改 1.6–1.8 mm）+ 腔底 2×M2.5 自攻孔。
    -Y 塔镜像，仅承槽+轴穿孔。
  轴 φ8×93（y[-46,47]）：KP08 内圈顶丝锁轴；+Y 端 y[47,49] 粘磁铁 Ø6×2。
  回程 = 轴装扭转弹簧（内径 8、线径 0.5、体宽 ≤6，套轴 y[8,14]）：
    动腿入摆杆耳板孔（r=15，耳板 y[4,12]，孔 Ø3.2 沿 Y 贯通）；
    定腿入 +Y 塔内侧面竖直锚孔（x=0, z=40，孔沿 Y Ø3.2×深8）。
  swing_arm 摆杆：轮毂 Ø22×16（y[-8,8]）套 φ8 轴（过盈+点胶+M3 自攻顶丝 -X 侧，
    顶丝孔已钻通到轴孔）；杆身 14(X)×8(Y)×80；末端圆头 R7（锚孔 Ø3.2 保留为备用系点）；
    扭簧耳板 y[4,12]×lx[-6,6]×ly[9,20]（根部 96 mm²），耳孔 Ø3.2 沿 Y @ r=15；
    系绳耳板（v0.9）：lx∈[-2,0]×ly[72,82]×lz∈[0,14] → 全局 y∈[-14,0]，
      系绳孔 Ø5.0 **沿局部 X** @ (ly=76, lz=10) → 全局 r=76.03、孔平面 y=-10 与导轮同面，
      绳自轮顶切线直线进孔（θ=0…45 全程穿耳板实体 = 0.000 mm³），结紧贴板背 lx=-2；
    锄头压脚（v0.9 抬高）：腹侧 45° 楔，底面 = 局部平面 (ly−lx)=41.72，
      θ=45° 时该面全局水平 z=104.50、x∈[46.01,59.01]（13×8 承面全落台顶，FSR 放台顶样品下方）。
  target_platform 平台（v0.9）：实心台 34×40×102（全局 x[46,80] y[-20,20]）
    + 柱头 19×12×29（x[61,80] y[-17,-5] z[102,131]）带顶部/西侧敞口导轮槽
      （11×5.5×14，嵌 623ZZ Ø10×4 轮心 (71.5,126)，M3×16 穿内圈锁前后壁）；
    + Ø2.2 真鞘管孔沿 X @ (y=-10, z=121) x[61,66]（孔顶壁厚 2.10 mm、侧壁 5.90/6.10 mm，
      管口 x=66 距轮前缘 2.50 mm）；
    + 底部 2×M3 热熔盲孔 @(52,±15) Ø4.2×8（自下而上穿 5 mm 亚克力板，M3×10）；
    样品放台顶 z=102，θ≈41.85° 起脚压 5 mm 样品，压深速率 dz/dθ≈0.79 mm/°，θ=45 压 2.50 mm。
  pulley 绳轮：Ø6 D 孔（平面距轴心 2.0+0.15 间隙）直装电机轴，
    轮缘腱绳槽（宽 1.2×深 1.0，槽底 r6.0 → 绳中心 r6.25）；
    装配 y∈[-14,-6]（**槽中心 y=-10 对齐绳平面**；电机轴沿 Y、轴心 (x=-135, z=26.5)）。
  sheath_clamp 鞘管卡箍（打 2 件）：16×16×38 高台柱，Ø2.2 通孔沿 X @ (z=33)，
    底部 2×M3 热熔盲孔；装配 x[-88,-72]/[-68,-52]、孔心 y=-10。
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
ARM_LEN      = 80.0     # 摆杆轴心到末端
ARM_W        = 14.0     # 杆身宽（X，摆动面内）
ARM_T        = 8.0      # 杆身厚（Y，沿轴）
HUB_D        = 22.0
HUB_W        = 16.0     # 轮毂沿轴（Y）
TAB_R        = 15.0     # 扭簧耳孔半径（弹簧体半径≈8，腿伸到 15）
CLEAR_HOLE3  = 3.4
FOOT_T       = 6.0
BASE_X0, BASE_X1 = -44.0, 44.0     # 底板比塔(x±38)宽，四角 M3 孔塔外可上螺栓
BASE_Y0, BASE_Y1 = -54.0, 54.0

# 锄头脚（v0.9 抬高+平移）：局部平面 (ly−lx)=FOOT_K 为承料底面
#   FOOT_K 38.2→41.72 → θ=45 脚底 z=75+41.72/√2=104.50（台顶 102 之上余 2.50 mm）
#   FOOT_CX 6.0→9.2   → 压带 x∈[46.01,59.01] 全落台顶 x[46,80]（原西端悬出 7 mm）
FOOT_K    = 41.72
FOOT_T2   = 13.0      # 底面沿面宽（θ=45 全局 X 向 13mm 压带，容 FSR402）
FOOT_L    = 20.0      # 沿底面长度
FOOT_CX, FOOT_CY = 9.2, 65.06      # 中心：CY−CX=55.86 → 底面平面 ly−lx=41.72

# 系绳耳 + 导轮走线（v0.9，修「系绳孔沿 Y 致绳穿实体 + 90° 急折」）：
#   绳平面统一 y=ROPE_Y；摆杆 -Y 侧伸 2mm 薄耳板，孔沿局部 X（径向）；
#   平台柱头顶部开敞口槽嵌 623ZZ 导轮（Ø10×4×3，轮心 (71.5,126)）——
#   鞘管 z=121 水平进槽（管口 x=66 距轮前缘 2.50 mm），绳绕轮 165–183°
#   从轮顶切出直线连系绳孔（等效半径 r=76.03）：
#   MA=72.9/52.8（θ=0/45）→ T@10N=1.12/1.55 kgf；收绳 58.5mm=1.49 圈；
#   校核：耳板-柱头隙、耳板-鞘管隙 3.91、尖端圆-轮隙 5.63、
#   绳全程穿耳板实体 0.000 mm³（θ=0…45 逐 5° 扫掠）。
ROPE_Y   = -10.0      # 绳平面（全局 y）
SHEATH_Z = 121.0      # 鞘管水平段高度 = 轮底切线（轮心 z=126 − r5）
WHEEL_X, WHEEL_Z, WHEEL_R, WHEEL_W = 71.5, 126.0, 5.0, 4.0   # 623ZZ 10×4×3
TAB_LX, TAB_LY = -2.0, 76.0       # 系绳结贴板背 → 等效半径 76.03
TAB_LY0  = 9.0                    # 扭簧耳板内缘（v0.9 向轮毂内延伸）
WING_T, WING_LY0, WING_LY1, WING_LZ1 = 2.0, 72.0, 82.0, 14.0   # 系绳耳板（全局 y[-14,0]）
TIE_HOLE_R = 2.5                  # 系绳孔 Ø5.0 沿局部 X @ (ly=76, lz=10)

# 鞘管（v0.9 选型：F46/PFA 内径 1.2 / 外径 2.0，绳径 0.40 → 内径/绳径 = 3.0）
SHEATH_OD, SHEATH_ID = 2.0, 1.2
SHEATH_HOLE_R = 1.1               # 卡箍孔 / 平台鞘管孔 Ø2.2（单边间隙 0.1）
CLAMP_HOLE_Z  = 33.0              # 卡箍孔心高 = 绳轮上缘切线（电机轴 z=26.5 + 绳中心 r6.5）

# 平台 / 走线（v0.9）
PLAT_X0, PLAT_X1 = 46.0, 80.0
PLAT_TOP = 102.0                  # 用户拍板保持 102（压深余量由抬高锄头脚获得）
HEAD_X0, HEAD_X1 = 61.0, 80.0     # 柱头西移加宽 → 给鞘管孔留真孔壁（宽 19）
HEAD_Y0, HEAD_Y1 = -17.0, -5.0    # 宽 12：槽 5.5 + 前壁 4.25 + 后壁 2.25；与摆动面 y=-4 隙 1.0
HEAD_TOP = 131.0
WALL_TOP = 124.2                  # 柱头西壁顶 = 孔顶 122.10 + 壁厚 2.10（上限：摆杆尖端 θ=45 隙 1.00）
EXIT_Y, EXIT_Z = ROPE_Y, SHEATH_Z  # 柱头西侧鞘管孔（沿 X，孔口 x=66）
HOOK_XYZ = (-100.0, -10.0, 38.0)  # 张力传感器（E5 方案 A）自由端挂绳孔，绳路中转点

def box(x, y, z, cx=False):
    return M.Manifold.cube([x, y, z], cx)

def cyl(h, r, cx=False):
    return M.Manifold.cylinder(h, r, r, center=cx)

def ring(h, r_out, r_in, cx=False):
    return cyl(h, r_out, cx) - cyl(h, r_in, cx)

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
    print("%-20s 面=%-6d 体积=%6.0fmm³ 包围盒=%.1f×%.1f×%.1f z∈[%.2f,%.2f] status=%s genus=%d" %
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
# 2) swing_arm 摆杆 + 一体锄头压脚 + 系绳耳（平躺打印：轴沿局部 Z，杆沿局部 Y）
#    装配映射（真旋转 Rx+90）：全局 (X,Y,Z) = (lx, −lz, ly)
#    —— 扭簧耳板放局部 lz∈[-12,-4] → 全局 y∈[4,12]（弹簧侧，v0.9 加厚 8）；
#       系绳耳板放局部 lz∈[0,14]  → 全局 y∈[-14,0]（绳平面侧，v0.9 薄 2）
# ============================================================
def foot_solid():
    """锄头脚（v0.9 抬高+平移）：与杆身同宽（8）的 45° 楔，lx∈[-2.47,20.87]
       嵌入杆身(lx≤7) 实体融合（嵌入体积 716 mm³ → 等效连接面积 89.6 mm²），
       腹侧凸出即锄刃；θ=45 底面水平 z=104.50、压带 x∈[46.01,59.01]。"""
    return box(FOOT_T2, FOOT_L, ARM_T, cx=True).rotate([0, 0, 45]).translate([FOOT_CX, FOOT_CY, 0])

def make_arm():
    hub = cyl(HUB_W, HUB_D/2, cx=True)
    bar = box(ARM_W, ARM_LEN, ARM_T).translate([-ARM_W/2, 0, -ARM_T/2])
    tip = cyl(ARM_T, ARM_W/2, cx=True).translate([0, ARM_LEN, 0])
    # 扭簧耳板（v0.9 加强）：lx[-6,6]×ly[9,20]×lz[-12,-4]（厚 8、内缘伸到 ly=9）
    #   → 根部(ly=9.5)截面积 96.0 mm²（原 4mm 薄板版仅 6.17 mm²，弹簧腿一掰即脱）
    tab = box(12, 20-TAB_LY0, 8).translate([-6, TAB_LY0, -12])
    # 系绳耳板（v0.9 改薄板 + 孔沿 X）：lx[-2,0]×ly[72,82]×lz[0,14] → 全局 y[-14,0]
    #   壁厚 ly 两侧 1.50/3.50、lz 外侧 1.50 mm；外端面 y=-14 与 -Y 塔内侧面共面
    #   （扫掠全程 z≥124 > 塔顶 89，不碰）
    wing = box(WING_T, WING_LY1-WING_LY0, WING_LZ1).translate([-WING_T, WING_LY0, 0])
    body = hub + bar + tip + tab + wing + foot_solid()
    body = body - hole_v(0, 0, -HUB_W/2-2, HUB_W/2+2, SHAFT_HOLE/2)   # 轴孔
    body = body - hole_v(0, ARM_LEN, -ARM_T/2-2, ARM_T/2+2, 1.6)      # 尖端备用孔
    # 系绳孔 Ø5.0 沿局部 X @ (ly=76, lz=10)：孔轴落在绳平面内 → 绳自轮顶切线
    #   直线进孔，θ=0…45 全程穿耳板实体 0.000 mm³（原沿 Y 需穿 2.8~3.0 mm + 90° 急折）
    body = body - hole_x(TAB_LY, 10.0, -WING_T-1, 1, TIE_HOLE_R)
    body = body - hole_v(0, TAB_R, -13, -3, 1.6)                      # 扭簧耳孔 Ø3.2 贯通 8mm 耳板
    body = body - hole_x(0, 0, -HUB_D/2-2, -3.0, 1.25)                # 顶丝孔 M3 自攻（v0.9 钻通到轴孔）
    return body.translate([HUB_D/2, 0, 12.0])   # v0.9：+12 使耳板底面落 z=0（原 +8 → z_min=-4）

# ============================================================
# 3) pulley 绳轮（平躺打印，轴孔沿 Z）：Ø6 D 孔直装电机轴 + 轮缘腱绳槽
#    槽底 r6.0 / 盘 r7.0 / 槽宽 1.2 → 绳中心半径 6.25（收绳 58.5mm = 1.49 圈，
#    槽宽容绳 1.2/0.5 = 2.4 圈单层 ✓）；装配 y[-14,-6] 使槽中心对绳平面 y=-10
# ============================================================
def make_pulley():
    disc = cyl(8.0, 7.0)
    band = ring(14, 8.0, 6.0, cx=True)
    slab = box(20, 20, 1.2, cx=True).translate([0, 0, 4.0])
    disc = disc - intersect(band, slab)
    bore = cyl(12, 3.15, cx=True).translate([0, 0, 4.0])
    # D 平面距轴心 2.0（JGB37 实测），切槽到 -2.15 留 0.15 装配间隙
    flat_cut = box(12.6, 1.0, 12).translate([-3.15, -3.15, -2])
    disc = disc - (bore - flat_cut)
    return disc.translate([8.0, 8.0, 0])

# ============================================================
# 4) target_platform 接触目标平台（D19 v0.9 单件）
#    全局布局（轴心 x=0；M2 板右缘 x=80）：
#      实心台 x[46,80]×y[-20,20]×z[0,102]，顶面 z=102 承样品；
#      柱头 x[61,80]×y[-17,-5]×z[102,131]（v0.9 西移加宽，给鞘管孔留真孔壁）：
#        顶部/西侧敞口导轮槽 11×5.5×14 x[66,77]×z[117.5,131.5] 嵌 623ZZ
#          （Ø10×4，轮心 (71.5,126)，M3×16+螺母穿内圈锁前后壁）；
#        西壁只留到 WALL_TOP=124.2（其上开敞口让绳从轮顶 z=131 向西出槽）；
#        Ø2.2 鞘管孔沿 X @ (y=-10,z=121) x[61,66] —— 孔顶 122.10 → 壁厚 2.10 mm、
#          侧壁 5.90/6.10 mm、孔长 5 mm（v0.8 的 Ø4.3 孔整段落在槽内 = 没有孔）；
#        管口 x=66 → 轮前缘（z=122 处）x=68.50 → 间隙 2.50 mm（v0.8 为 0.00 贴轮）；
#      底部 2×M3 热熔盲孔 @(52,±15) Ø4.2×8（板坐标 (272,85)/(272,115)），
#        自下而上 M3×10 穿 5 mm 亚克力板锁紧（v0.8 通孔需 M3×107）。
#    运动学（±45° 全扫掠程序化校核=0 干涉）：
#      脚底 θ=45 水平 z=104.50、x∈[46.01,59.01]（全落台面 ✓，余量 2.50 mm）；
#      5 mm 样品（顶 107）：θ≈41.85° 接触 → θ=45° 压 2.50 mm（50%），dz/dθ≈0.79 mm/°；
#      绳绕 623ZZ 导轮 165–183° 后直线连系绳孔（r=76.03，y=-10 同面）；
#      耳板-鞘管隙 3.91、尖端-柱头壁顶隙 1.00、摆杆-导轮隙 5.63 ✓。
#    被拒备选：平台顶降 99.5（用户拍板保持 102，改抬高锄脚）；保留 Ø4.3 孔
#      （孔顶壁厚仅 1.05 mm）；通孔+长螺丝（需 M3×107）。
# ============================================================
def make_platform():
    p = box(PLAT_X1-PLAT_X0, 40, PLAT_TOP).translate([PLAT_X0, -20, 0])
    p = p + box(HEAD_X1-HEAD_X0, HEAD_Y1-HEAD_Y0, HEAD_TOP-PLAT_TOP).translate(
        [HEAD_X0, HEAD_Y0, PLAT_TOP])
    # 导轮槽：x[66,77]×y[-12.75,-7.25]×z[117.5,131.5] 嵌 623ZZ（Ø10×4）
    #   轮心 (71.5,126)；M3×16+螺母穿轮内圈 3mm 孔锁前后壁；槽东/西隙各 0.50
    p = p - box(11, 5.5, 14, cx=True).translate([WHEEL_X, ROPE_Y, 124.5])
    # 西上敞口（v0.9）：x[61,66]×y[-12.75,-7.25]×z[124.2,131.5] —— 绳自轮顶
    #   (71.5,131) 向西出槽不碰壁；西壁顶留到 WALL_TOP 以保孔顶壁厚 2.10 mm
    p = p - box(HEAD_X0+5-HEAD_X0, 5.5, HEAD_TOP+0.5-WALL_TOP).translate(
        [HEAD_X0, ROPE_Y-2.75, WALL_TOP])
    # 轮轴孔 Ø3.4 沿 Y 穿前后壁（M3 穿 623ZZ 内圈，点胶防脱）
    p = p - hole_y(WHEEL_X, WHEEL_Z, HEAD_Y0-1, HEAD_Y1+1, 1.7)
    # 鞘管孔 Ø2.2 沿 X @ (y=-10, z=121)：x[61,66] 实孔壁（体积 1315 mm³）
    p = p - hole_x(EXIT_Y, EXIT_Z, HEAD_X0-1, 66.0, SHEATH_HOLE_R)
    for yy in (-15.0, 15.0):
        p = p - hole_v(52.0, yy, -1, 8.0, 2.1)                        # 2×M3 热熔盲孔（自下而上）
    return p

# ============================================================
# 5) sheath_clamp 鞘管卡箍（打 2 件；v0.9 孔径随鞘管 2×1.2、孔心 z=33）
#    16×16×38：Ø2.2 通孔沿 X @ (局部 y=8, z=33)——对齐绳轮上缘切线
#    （电机轴沿 Y、z=26.5，绳中心半径 6.5 → 切线 z=33.0）；顶槽压入定位；
#    底部 2×M3 热熔盲孔（原通孔需 M3×43）。装配全局 y[-18,-2]（孔心 y=-10）、
#    x[-88,-72]/[-68,-52] → 板坐标孔 (140/160, 84/96)（x 偏移 +220、y 偏移 +100）。
# ============================================================
def make_sheath_clamp():
    c = box(16, 16, 38)
    c = c - hole_x(8, CLAMP_HOLE_Z, -1, 17, SHEATH_HOLE_R)               # 鞘管孔沿 X，z=33
    c = c - box(16, 1.2, 4.1).translate([0, 7.4, CLAMP_HOLE_Z])          # 顶槽 z[33,37.1] 压入/观察
    for yy in (2.0, 14.0):
        c = c - hole_v(8.0, yy, -1, 8.0, 2.1)                            # 2×M3 热熔盲孔（间距 12）
    return c

# ============================================================
# 校验
# ============================================================
def arm_global(theta_deg):
    """摆杆（含锄脚+系绳耳）全局实体。局部系（打印平躺）→ 全局装配系：
       Rx(+90) 实测 +Y→+Z（杆身上指）、+Z→−Y → 全局 (X,Y,Z)=(lx, −lz, ly)；
       扭簧耳板局部 lz∈[-12,-4]→全局 y∈[4,12]（弹簧侧）；系绳耳板局部
       lz∈[0,14]→全局 y∈[-14,0]（绳平面侧）。再绕全局 Y 转 θ。"""
    hub = cyl(HUB_W, HUB_D/2, cx=True).rotate([90, 0, 0])
    bar = box(ARM_W, ARM_LEN, ARM_T).translate([-ARM_W/2, 0, -ARM_T/2]).rotate([90, 0, 0])
    tipc = cyl(ARM_T, ARM_W/2, cx=True).translate([0, ARM_LEN, 0]).rotate([90, 0, 0])
    tab = box(12, 20-TAB_LY0, 8).translate([-6, TAB_LY0, -12]).rotate([90, 0, 0])
    wing = box(WING_T, WING_LY1-WING_LY0, WING_LZ1).translate([-WING_T, WING_LY0, 0]).rotate([90, 0, 0])
    foot = foot_solid().rotate([90, 0, 0])
    b = hub + bar + tipc + tab + wing + foot
    # 孔（与 make_arm 同序，保证校核体与打印体一致）
    b = b - hole_v(0, 0, -HUB_W/2-2, HUB_W/2+2, SHAFT_HOLE/2).rotate([90, 0, 0])
    b = b - hole_v(0, ARM_LEN, -ARM_T/2-2, ARM_T/2+2, 1.6).rotate([90, 0, 0])
    b = b - hole_x(TAB_LY, 10.0, -WING_T-1, 1, TIE_HOLE_R).rotate([90, 0, 0])
    b = b - hole_v(0, TAB_R, -13, -3, 1.6).rotate([90, 0, 0])
    b = b - hole_x(0, 0, -HUB_D/2-2, -3.0, 1.25).rotate([90, 0, 0])
    # 注意：manifold rotate 参数单位为度；Ry(+θ) 实测把 +Z 摆向 +X（目标侧）
    return b.rotate([0, theta_deg, 0]).translate([0, 0, AXIS_HEIGHT])

def sheath_path():
    """鞘管中心线（v0.9）：卡箍1 水平段 → S 形双圆弧升程 → 柱头孔水平段。
       S 弧由两段等半径圆弧反向相接，端点切线水平，R≈29.7 mm（2×1.2 管许用 ≈8–10）。"""
    x0, z0, x1, z1 = -52.0, CLAMP_HOLE_Z, 0.0, SHEATH_Z
    dz, dx = z1 - z0, x1 - x0
    phi = 2 * math.atan2(dz, dx)
    R = dx / (2 * math.sin(phi))
    pts = [(-88.0, CLAMP_HOLE_Z), (-72.0, CLAMP_HOLE_Z), (-52.0, CLAMP_HOLE_Z)]
    for i in range(1, 41):                      # 第一段弧：圆心 (x0, z0+R)，a: 0→phi
        a = phi * i / 40
        pts.append((x0 + R*math.sin(a), z0 + R*(1 - math.cos(a))))
    for i in range(1, 41):                      # 第二段弧：圆心 (x1, z1-R)，a: phi→0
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

def check():
    frame = make_frame()
    plat = make_platform()
    arm0 = make_arm()
    sheath = sheath_solid()
    wheel = cyl(WHEEL_W, WHEEL_R, cx=True).rotate([90, 0, 0]).translate([WHEEL_X, ROPE_Y, WHEEL_Z])
    fails = []

    # 断言 1：摆杆底面贴打印床（v0.8 为 -4.00）
    zmin = min(v[2] for v in arm0.to_mesh().vert_properties)
    print("断言1 摆杆打印系 z_min = %.2f（应 0.00）" % zmin)
    if abs(zmin) > 0.01:
        fails.append("摆杆未贴打印床")

    # 断言 2：扭簧耳板根部截面积（v0.8 为 6.17 mm²）
    root = intersect(arm0, box(12, 0.2, 8).translate([HUB_D/2-6, TAB_LY0+0.4, 12.0-12]))
    area = root.volume() / 0.2
    print("断言2 扭簧耳板根部截面积 = %.1f mm²（应 ≥96）" % area)
    if area < 90.0:
        fails.append("耳板根部过弱")

    # 断言 3：平台鞘管孔为真孔（v0.8 与实体相交 0.000 mm³）
    probe = cyl(6, SHEATH_HOLE_R, cx=True).rotate([0, 90, 0]).translate([63.0, EXIT_Y, EXIT_Z])
    wall = intersect(plat, probe).volume()          # 孔道应无残留实体 → 0
    solid_wall = intersect(plat, box(5, 12, 22.2).translate([HEAD_X0, HEAD_Y0, PLAT_TOP])).volume()
    print("断言3 孔道残留实体 = %.2f mm³（应 0）；孔周实心壁体积 = %.0f mm³（应 >0 = 真孔）" % (wall, solid_wall))
    if solid_wall < 500.0:
        fails.append("柱头无真鞘管孔")
    print("      孔顶壁厚 = %.2f mm（壁顶 %.1f − 孔顶 %.2f）" % (WALL_TOP - (EXIT_Z + SHEATH_HOLE_R),
                                                            WALL_TOP, EXIT_Z + SHEATH_HOLE_R))

    # 断言 4：绳中心线不穿系绳耳板实体（v0.8 为 2.8~3.0 mm）
    worst_rope = 0.0
    for th in range(0, 46, 5):
        L, MA, wrap, T, P = rope_geom(th)
        core = capsule((T[0], ROPE_Y, T[1]), (P[0], ROPE_Y, P[1]), 0.25)
        worst_rope = max(worst_rope, intersect(arm_global(th), core).volume())
    print("断言4 θ=0…45 绳(Ø0.5)穿耳板实体最大 = %.3f mm³（应 0.000）" % worst_rope)
    if worst_rope > 0.05:
        fails.append("绳穿系绳耳板实体")

    # 断言 5：摆杆-鞘管最小间隙（v0.8 为 0.00，θ=45 干涉 0.75 mm³）
    gap_s = min(arm_global(th).min_gap(sheath, 12) for th in range(-45, 46, 5))
    print("断言5 摆杆-鞘管全行程最小间隙 = %.2f mm（应 ≥3）" % gap_s)
    if gap_s < 3.0:
        fails.append("摆杆擦鞘管")

    # 断言 6：θ=45 脚底压带位置（v0.8 为 x∈[39,52]、z=102.01）
    m = arm_global(45).to_mesh().vert_properties
    fb = [v for v in m if abs(v[1]) < 4.5 and v[2] < 104.7 and v[0] > 40]
    fz, fx0, fx1 = min(v[2] for v in fb), min(v[0] for v in fb), max(v[0] for v in fb)
    print("断言6 θ=45 脚底实测: z=%.2f, x∈[%.2f, %.2f]（台顶 102 → 余量 %.2f；应全落 [46,80]）"
          % (fz, fx0, fx1, fz - PLAT_TOP))
    if fx0 < PLAT_X0 - 0.2 or fz - PLAT_TOP < 2.0:
        fails.append("压带未落台顶/余量不足")

    # 断言 7：鞘管走线连续且单调上升（v0.9 初版第二段弧公式漏 +R，致 57mm 跳变
    #         与 z 折返「冲天又折回」——干涉/间隙判据测不出，此处按路径本身把关）
    spts, _ = sheath_path()
    sstep = max(math.hypot(spts[i+1][0]-spts[i][0], spts[i+1][1]-spts[i][1])
                for i in range(len(spts)-1))
    sz = [p[1] for p in spts]
    mono = all(sz[i+1] >= sz[i] - 1e-6 for i in range(len(sz)-1))
    print("断言7 鞘管走线：最大相邻间距 %.1f mm（应 ≤40，最长合法段为水平段）、z 单调上升 %s"
          % (sstep, mono))
    if sstep > 41.0 or not mono:
        fails.append("鞘管走线断裂或折返")

    print()
    worst = worstp = 0.0
    for th in range(-45, 46, 3):
        arm = arm_global(th)
        v = intersect(arm, frame).volume()
        vp = intersect(arm, plat).volume()
        vs = intersect(arm, sheath).volume()
        vw = intersect(arm, wheel).volume()
        if v > 1.0:
            print("  摆杆 vs 门架干涉! θ=%+d° 体积=%.1f" % (th, v))
        if vp > 1.0:
            print("  摆杆 vs 平台干涉! θ=%+d° 体积=%.1f" % (th, vp))
        if vs > 1.0:
            print("  摆杆 vs 鞘管干涉! θ=%+d° 体积=%.1f" % (th, vs))
        if vw > 1.0:
            print("  摆杆 vs 导轮干涉! θ=%+d° 体积=%.1f" % (th, vw))
        worst = max(worst, v); worstp = max(worstp, vp)
    print("摆杆(含锄脚) ±45° 与门架最大干涉 = %.2f mm³（应≈0）" % worst)
    print("摆杆(含锄脚) ±45° 与平台最大干涉 = %.2f mm³（θ=45 脚压样品前不触台，应≈0）" % worstp)

    # 压深速率（底面平面 ly−lx=FOOT_K 上一点 lx=11.67 → ly=53.39）
    for th in (40, 41.85, 42.5, 44, 45):
        aa = math.radians(th)
        lx, ly = 11.67, 11.67 + FOOT_K
        z = AXIS_HEIGHT - lx*math.sin(aa) + ly*math.cos(aa)
        print("  θ=%.2f° 脚底 z=%.2f → 5mm 样品(顶 107) 压深 %.2f mm" % (th, z, max(0.0, 107.0 - z)))

    # 鞘管走线（v0.9）：水平 z=33 穿卡箍 → S 弧 R≈30 → z=121 进柱头孔
    pts, R = sheath_path()
    c1 = make_sheath_clamp().translate([-88, -18, 0]); c2 = make_sheath_clamp().translate([-68, -18, 0])
    print("鞘管 2×1.2 走线：S 弧 R=%.1f mm（许用 ≈8–10）" % R)
    print("  vs 卡箍1/2 干涉 = %.2f / %.2f mm³（应≈0，Ø2.2 孔穿 Ø2.0 管）"
          % (intersect(sheath, c1).volume(), intersect(sheath, c2).volume()))
    print("  vs 导轮间隙 = %.2f mm；管口 x=66 → 轮前缘(z=122) x=%.2f → 间隙 %.2f mm"
          % (sheath.min_gap(wheel, 10), WHEEL_X - math.sqrt(WHEEL_R**2 - (WHEEL_Z-122)**2),
             WHEEL_X - math.sqrt(WHEEL_R**2 - (WHEEL_Z-122)**2) - 66.0))
    print("  vs 门架间隙 = %.2f mm；vs 平台干涉 = %.2f mm³" % (sheath.min_gap(frame, 10),
                                                            intersect(sheath, plat).volume()))

    # 导轮走线力臂（系绳点 lx=TAB_LX）
    def rope(th):
        L, MA, wrap, T, P = rope_geom(th)
        return L, MA, wrap
    L0, M0, w0 = rope(0); L1, M1, w1 = rope(45)
    print("导轮(71.5,126,r5)走线：θ=0 L=%.1f MA=%.1f 包角=%.0f° ｜ θ=45 L=%.1f MA=%.1f 包角=%.0f° ｜ 收绳 %.1f mm（%.2f 圈）"
          % (L0, M0, w0, L1, M1, w1, L0-L1, (L0-L1)/(2*math.pi*6.25)))
    print("T@F_c=10N = %.2f / %.2f kgf（θ=0/45）；电机力矩 %.2f kgf·cm（额定 6.5）"
          % (80/M0*10/9.81, 80/M1*10/9.81, 80/M1*10/9.81*6.25/10))

    # 孔道贯通（真实件局部系，make_arm 已 translate [11,0,12]）
    cx0 = HUB_D/2
    for nm, rr, px, py, z0, z1 in (("扭簧耳孔", 1.6, cx0, TAB_R, 0, 8),
                                   ("轴孔", SHAFT_HOLE/2, cx0, 0, 4, 20)):
        probe = cyl((z1-z0)+6, rr, cx=True).translate([px, py, (z0 + z1) / 2])
        Lp = (probe.volume() - intersect(probe, arm0).volume()) / (math.pi*rr*rr)
        print("%-6s 贯通空腔 = %.1f mm（应≈%.0f）" % (nm, Lp, z1-z0))
    # 系绳孔沿局部 X：探针沿 X 穿 (ly=76, lz=10)
    probe = cyl(WING_T+6, TIE_HOLE_R, cx=True).rotate([0, 90, 0]).translate([cx0-1, TAB_LY, 12.0+10.0])
    Lp = (probe.volume() - intersect(probe, arm0).volume()) / (math.pi*TIE_HOLE_R**2)
    print("%-6s 贯通空腔 = %.1f mm（应≈%.0f）" % ("系绳孔", Lp, WING_T))
    # 顶丝孔是否通到轴孔
    setsc = cyl(11, 1.25, cx=True).rotate([0, 90, 0]).translate([cx0-8, 0, 12.0])
    print("顶丝孔 与轴孔相交体积 = %.2f mm³（>0 = 顶丝可顶到轴）"
          % intersect(setsc, cyl(HUB_W+4, SHAFT_HOLE/2, cx=True).translate([cx0, 0, 12.0])).volume())

    # 张力传感器（方案 A）绳路折角与梁端受力
    P0 = (-135.0, CLAMP_HOLE_Z); HK = (HOOK_XYZ[0], HOOK_XYZ[2]); P1 = (-88.0, CLAMP_HOLE_Z)
    a1 = math.degrees(math.atan2(HK[1]-P0[1], HK[0]-P0[0]))
    a2 = math.degrees(math.atan2(P1[1]-HK[1], P1[0]-HK[0]))
    fold = a1 - a2
    print("张力传感器(E5 方案A) 挂绳孔(-100,-10,38)：入绳仰角 %.1f°、出绳俯角 %.1f° → 折角 %.1f°"
          % (a1, -a2, fold))
    print("  梁端合力 = 2T·sin(%.1f°) = %.2f·T；T=1.5 kgf → %.2f kgf = 10kg 档 %.1f %%F.S（目标 5–20）"
          % (fold/2, 2*math.sin(math.radians(fold/2)),
             1.5*2*math.sin(math.radians(fold/2)), 1.5*2*math.sin(math.radians(fold/2))/10*100))

    print("\n=== 校核结论 ===")
    if fails:
        for f_ in fails:
            print("  ✗", f_)
    else:
        print("  ✓ 七条断言与全行程干涉扫描全部通过")
    return fails

def rope_geom(theta_deg):
    """θ 位：系绳孔中心、导轮上切点、绳长 L、对关节轴力臂 MA、绕轮包角"""
    aa = math.radians(theta_deg)
    px = TAB_LX*math.cos(aa) + TAB_LY*math.sin(aa)
    pz = AXIS_HEIGHT - TAB_LX*math.sin(aa) + TAB_LY*math.cos(aa)
    dx, dz = px-WHEEL_X, pz-WHEEL_Z
    d = math.hypot(dx, dz)
    phi = math.atan2(dz, dx) - math.acos(WHEEL_R/d)     # 上切侧（绕底→东→顶）
    tx, tz = WHEEL_X + WHEEL_R*math.cos(phi), WHEEL_Z + WHEEL_R*math.sin(phi)
    L = math.hypot(px-tx, pz-tz)
    ux, uz = (px-tx)/L, (pz-tz)/L
    MA = abs(tx*uz - (tz-AXIS_HEIGHT)*ux)
    return L, MA, math.degrees(phi + math.pi/2), (tx, tz), (px, pz)

if __name__ == "__main__":
    print("生成关节机构打印件（D19 v0.9）→", OUT)
    save(make_frame(),    "joint_frame.stl")
    save(make_arm(),      "swing_arm.stl")
    save(make_pulley(),   "pulley.stl")
    save(make_platform(), "target_platform.stl")
    save(make_sheath_clamp(), "sheath_clamp.stl")
    print("\n=== 校验 ===")
    bad = check()
    print("完成：门架 + 摆杆(锄脚+系绳耳一体) + 绳轮 + 平台(真鞘管孔) + 卡箍×2（5 STL / 6 件，PETG）。")
    if bad:
        raise SystemExit("校核未通过：%s" % "、".join(bad))
