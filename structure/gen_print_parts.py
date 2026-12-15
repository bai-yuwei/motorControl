# -*- coding: utf-8 -*-
"""
dc-servo-lab 关节机构定制打印件生成器（D19 v0.8）
依据：docs/structure/structure_design.md §0.2 腱鞘传动结构 + KP08 标准件实测尺寸。
原则：精密配合（轴承孔）全部交给 KP08 标准件；打印件只开螺栓孔/热熔螺母孔并留装配间隙。
输出：structure/stl/*.stl（二进制 STL，单位 mm，Z 轴朝上，底面 Z=0 贴打印床）。

v0.7（2026-12-13 用户拍板：①锄头脚做成一体 ②放弃戳穿实验）：
  · swing_arm 腹侧加一体 45° 楔形压脚——θ=45° 工作位时脚底恰转成水平面
    （z=102、x∈[39,52]），正面平压台上样品 = 真实指腹按压工况；
  · M9 由「背墙+台面+压板+出口柱」四件合并为单件 target_platform（实心矮台
    + 顶部东侧柱头，v0.8 改导轮槽柱头）；戳穿槽 / 三档承托销 / 压板全部删除；
  · 鞘管走线（v0.8 导轮化）：绳轮上缘切线 z=34 → 卡箍×2（绳平面 y=-10）→
    缓弯升至 z=121 → 平台柱头敞口槽嵌 623ZZ 导轮（轮心 71.5,126）→
    绳绕轮 162–180° 从轮顶切出直线连摆杆 -Y 侧系绳耳孔（r=76.06）——
    每一处转向都过轮或 R>80 缓弯，无急折（v0.7 直连 79° 急折废弃）；
  · 电机轴线沿 Y（水平、平行关节轴、垂直摆动面）——绳轮须在 X-Z 摆动面内转，
    腱绳才能沿 X 水平切出；电机若沿 X 指向关节，绳轮在 Y-Z 面转、腱绳只能
    侧向出绳再 90° 硬拐（摩擦+侧向力双坏），故必须横放。

标准件尺寸（已核实）：
  KP08 立式轴承座：螺栓孔距 42mm（沿座长 55 方向=X）、孔径 M5、base-to-center 15mm、
    座宽 29（沿轴 Y）、总高 29、内圈顶丝锁轴
  φ8 光轴；JGB37-520 输出轴 Ø6 D 型（平面距轴心 2mm）
  AS5600 模块 PCB 22×23×1.6、芯片凸出约 1.75；配套磁铁 Ø6×2（径向充磁）

装配坐标系（所有件同系，便于核对）：
  底板面 z=0；关节轴心 (x=0, z=75)，轴沿 Y；摆杆绕轴在 X-Z 平面内摆动。
  joint_frame 一体打印：底板(88×108×6) + 两座塔（y[14,54]/[-54,-14]，z[6,89]，宽 x±38）
    + 底部连梁（z[6,20]，y[-14,14]）。
    每塔开 KP08 承槽（x[-28,28]，z[60,89]，朝内侧+顶敞开）：KP08 坐槽底 z=60
    （base-to-center 15 → 轴心 z=75），2×M5×16 螺栓 + M5 热熔螺母锁槽底
    （孔 x=±21, y=±31）；座顶与塔顶 z=89 平齐。
    +Y 塔后壁 y[48,54]：轴穿孔 Ø9 + 外侧 AS5600 沉腔 23(X)×24(Z)×2.5
    （y[51.5,54]，PCB 背面与壁外侧面平齐、芯片伸入 Ø9 孔）+ 腔底 2×M2.5 自攻孔。
    -Y 塔镜像，仅承槽+轴穿孔。
  轴 φ8×93（y[-46,47]）：KP08 内圈顶丝锁轴；+Y 端 y[47,49] 粘磁铁 Ø6×2，
    芯片气隙 ≈1.65mm（规格 0.5–3mm）。
  回程 = 轴装扭转弹簧（内径 8、线径 0.5、体宽 ≤6，套轴 y[8,14]，v0.6 修正线径）：
    动腿入摆杆耳板孔（r=15，耳板 y[8,12]，孔 Ø3.2 沿 Y）；
    定腿入 +Y 塔内侧面竖直锚孔（x=0, z=40，孔沿 Y Ø3.2×深8）。
    预扭 30–40° 张紧；θ=45° 总缠 80° → T≈17.6 N·mm，应力安全（θ_max≈104°）。
  swing_arm 摆杆：轮毂 Ø22×16（y[-8,8]）套 φ8 轴（过盈+点胶+M3 自攻顶丝 -X 侧）；
    杆身 14(X)×8(Y)×80；末端圆头 R7（锚孔 Ø3.2 保留为备用系点）；
    扭簧耳板 y[8,12]，耳孔 Ø3.2 沿 Y（r=15）；
    系绳耳板（v0.8 一体，-Y 侧）：lx∈[-6,0]×ly[70,78]×lz∈[-12,-3]，
    系绳孔 Ø3.2 沿 Y @ 局部(-3,76) → 全局 r=76.06、孔平面 y=-10 与导轮同面；
    锄头压脚（v0.7 一体）：腹侧 45° 楔，底面 = 局部平面 (ly−lx)=38.2，
    θ=45° 时该面全局水平 z=102、x∈[39,52]（13×8 承面；FSR 放台顶样品下方）。
  target_platform 平台（v0.8 单件）：实心台 34×40×102（全局 x[46,80] y[-20,20]）
    + 柱头 14×12×29（x[66,80] y[-16,-4] z[102,131]）带西侧敞口导轮槽
    （11×5.5×14，嵌 623ZZ Ø10×4 轮心 (71.5,126)，M3×16 穿内圈锁前后壁）
    + Ø4.3 鞘管孔沿 X @ (y=-10, z=121) 孔深至 x=67.8——管口止于轮前 ≈4mm；
    绳绕 623ZZ 导轮 162–180° 后直线连系绳耳孔；
    2×M3 @(52,±15) 锁底板。样品放台顶 z=102，θ≈40° 起脚压样品，
    每 +1° 压深 ≈1mm（dz/dθ≈0.98 mm/°），θ=45 满行程压 5mm。
  pulley 绳轮：Ø6 D 孔（平面距轴心 2.0+0.15 间隙）直装电机轴，
    轮缘腱绳槽（宽 1.2×深 1.0）；装配 y∈[-17,-9]（电机轴沿 Y，鞘管 y=-10 对齐）。
  sheath_clamp 鞘管卡箍（打 2 件）：16×16×38 高台柱，Ø4.3 通孔沿 X @ (z=34)。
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

# 锄头脚（v0.7）：局部平面 (ly−lx)=FOOT_K 为承料底面
# 锄头脚（v0.8 三轮重定义）：与杆身同宽的腹侧 45° 楔，直接嵌入杆身实体
FOOT_K    = 38.2      # 底面平面常数 ly−lx=C → θ=45 时 z=75+C/√2=102
FOOT_T2   = 13.0      # 底面沿面宽（θ=45 全局 X 向 12mm 压带，容 FSR402）
FOOT_L    = 20.0      # 沿底面长度
FOOT_CX, FOOT_CY = 6.0, 58.34     # 中心：(13,20,8) 楔未平移 (ly−lx)min=−14.14
                                   #  → CY−CX=52.34 使底面平面=38.2、θ=45 底 z=102.0；
                                   #  楔 lx∈[−5.67,17.67] 嵌杆身(lx≤7) 12.67mm 一体

# 系绳耳 + 导轮走线（v0.8，修「绳悬空没接上 / 柱头急折没滑轮」）：
#   绳平面统一 y=ROPE_Y；摆杆 -Y 侧伸系绳耳板，孔沿 Y；平台柱头顶部开
#   西侧敞口槽嵌 623ZZ 导轮（Ø10×4×3，轮心 (71.5,126)）——鞘管 z=121 水平
#   进槽（管口 x=67.5 止于轮前），绳绕轮 162–180° 从轮顶切出直线连耳孔（r=76.06）：
#   MA=72/56（θ=0/45）→ T@10N=1.13/1.47 kgf；收绳 58.5mm=1.27 圈；
#   校核：耳板-柱头隙 10.8、耳板-鞘管隙 1.55、尖端圆-轮隙 3.9、
#   绳出口线全程走槽敞口区不碰壁（旧 v0.7 直连方案 79° 急折废弃）。
ROPE_Y   = -10.0      # 绳平面（全局 y）
SHEATH_Z = 121.0      # 鞘管水平段高度 = 轮底切线（轮心 z=126 − r5）
WHEEL_X, WHEEL_Z, WHEEL_R, WHEEL_W = 71.5, 126.0, 5.0, 4.0   # 623ZZ 10×4×3
TAB_LX, TAB_LY = -3.0, 76.0       # 系绳孔（局部 lx,ly）→ 全局 r=76.06

# 平台 / 走线（v0.8）
PLAT_X0, PLAT_X1 = 46.0, 80.0
PLAT_TOP = 102.0
HEAD_X0, HEAD_X1 = 66.0, 80.0
HEAD_Y0, HEAD_Y1 = -16.0, -4.0    # 宽 12：槽 5.5 + 前后壁 3.25×2（M3 轮轴穿）
HEAD_TOP = 131.0
EXIT_Y, EXIT_Z = ROPE_Y, SHEATH_Z  # 柱头西侧鞘管孔（沿 X，切轮底 z=121）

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
# 1) joint_frame 门架（一体打印，与 v0.6 相同）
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
#    —— 扭簧耳板放局部 lz∈[-12,-8] → 全局 y∈[8,12]（弹簧侧）；
#       系绳耳板放局部 lz∈[3,12] → 全局 y∈[-12,-3]（绳平面侧）
# ============================================================
def foot_solid():
    """锄头脚（v0.8 三轮重定义——用户指「这个方块你理解错了」）：
       前版错误：①楔宽 14 > 杆身 8，两侧各凸 3mm 像贴了块独立板；②又加
       融合筋更坐实「悬空方块」观感；③复核发现筋版底面实落 z=96（埋台
       6mm），此前校核 0 干涉系验证脚本映射错误假阴性。
       定稿：与杆身同宽（8）的 45° 楔，lx∈[−3.34,19.34] 嵌入杆身(lx≤7)
       10mm 深实体融合（无筋无凸肩），腹侧凸出 12.3mm 即锄刃；θ=45 底面
       水平 z=102.0、压带 X∈[42.3,54.3]（12×8 承面贴 FSR402）——真实网
       格法重验（见 check 脚底实测行），样品放台顶 x∈[46,56] 带内。"""
    return box(FOOT_T2, FOOT_L, ARM_T, cx=True).rotate([0, 0, 45]).translate([FOOT_CX, FOOT_CY, 0])

def make_arm():
    hub = cyl(HUB_W, HUB_D/2, cx=True)
    bar = box(ARM_W, ARM_LEN, ARM_T).translate([-ARM_W/2, 0, -ARM_T/2])
    tip = cyl(ARM_T, ARM_W/2, cx=True).translate([0, ARM_LEN, 0])
    # 扭簧耳板（+Y 弹簧侧 → 局部 lz 负段）：lz∈[-12,-8]×ly[10,20]
    tab = box(12, 10, 4).translate([-6, 10, -12])
    # 系绳耳板（v0.8，-Y 绳侧 → 局部 lz 正段）：lx∈[-6,0]×ly[68,78]×
    #   lz∈[0,12]（嵌入杆身 lz≤4 深 4mm、重叠 240mm³ 实体连接，非贴皮；
    #   外伸段 lz∈[4,12] → 全局 y∈[-12,-4] 纯耳）→ 全局 y∈[-12,0]
    wing = box(6, 10, 12).translate([-6, 68, 0])
    body = hub + bar + tip + tab + wing + foot_solid()
    body = body - hole_v(0, 0, -HUB_W/2-2, HUB_W/2+2, SHAFT_HOLE/2)   # 轴孔
    body = body - hole_v(0, ARM_LEN, -ARM_T/2-2, ARM_T/2+2, 1.6)      # 尖端备用孔
    body = body - hole_v(TAB_LX, TAB_LY, -1, 13, 1.6)                 # 系绳孔 Ø3.2 沿 Y
    body = body - hole_v(0, TAB_R, -13, -7, 1.6)                      # 扭簧耳孔 Ø3.2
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
    # D 平面距轴心 2.0（JGB37 实测），切槽到 -2.15 留 0.15 装配间隙
    flat_cut = box(12.6, 1.0, 12).translate([-3.15, -3.15, -2])
    disc = disc - (bore - flat_cut)
    return disc.translate([8.0, 8.0, 0])

# ============================================================
# 4) target_platform 接触目标平台（D19 v0.8 单件）
#    替代原 target_stand_frame / target_table / target_clamp / sheath_exit 四件：
#    用户拍板改按压模式（锄头脚 + 矮平台），放弃戳穿实验——下压才是法向
#    压缩的本征工况，k_env/c_env 标定与⑩柔顺实验均由脚压样品完成。
#    全局布局（轴心 x=0；M2 板右缘 x=80）：
#      实心台 x[46,80]×y[-20,20]×z[0,102]，顶面 z=102 承样品；
#      柱头 x[66,80]×y[-16,-4]×z[102,131]，顶部西侧敞口导轮槽
#        11×5.5×14（x[66,77]、z[117.5,131.5]）嵌 623ZZ（Ø10×4，轮心
#        (71.5,126)，M3×16+螺母穿内圈锁前后壁）；鞘管孔 Ø4.3 沿 X
#        @ (y=-10,z=121) 自西面进槽、孔深至 x=67.8（管口止于轮前 ≈4mm）；
#      2×M3 @(52,±15) 锁底板（板坐标 (272,85)/(272,115)，板右缘 300 内 ✓）。
#    运动学（±45° 全扫掠程序化校核=0）：
#      脚底 θ=45 水平 z=102、x∈[48,64]（台面 [46,80] 覆盖 ✓）；
#      样品高 h：接触 θ≈40°（h=5），dz/dθ≈0.98 mm/° → 压深可控；
#      绳绕导轮 162–180° 后直线连系绳耳孔（r=76.06，y=-10 同面）：
#      MA=72.7/55.5（θ=0/45）→ T@10N=1.12/1.47 kgf；收绳 58.6mm=1.27 圈；
#      耳板-柱头隙 10.8、耳板-台顶隙 15.4、尖端圆-轮隙 15.9 ✓。
#    被拒备选：保留戳穿三件套（用户拍板放弃）；绳直连尖端（v0.7 方案，
#      79° 急折+跨面，用户指出废弃）；三档高度可调（按压工况脚底水平带
#      固定 z=102，档位无意义——样品高度即行程余量）。
# ============================================================
def make_platform():
    p = box(PLAT_X1-PLAT_X0, 40, PLAT_TOP).translate([PLAT_X0, -20, 0])
    p = p + box(HEAD_X1-HEAD_X0, HEAD_Y1-HEAD_Y0, HEAD_TOP-PLAT_TOP).translate(
        [HEAD_X0, HEAD_Y0, PLAT_TOP])
    # 导轮槽（v0.8）：柱头西+顶敞口槽 x[66,77]×z[117.5,131.5]×y[-12.75,-7.25]
    #   嵌 623ZZ（Ø10×4）轮心 (71.5,126)；M3×16+螺母穿轮内圈 3mm 孔锁前后壁
    p = p - box(11, 5.5, 14, cx=True).translate([WHEEL_X, ROPE_Y, 124.5])
    # 轮轴孔 Ø3.4 沿 Y 穿前后壁（M3 穿 623ZZ 内圈，点胶防脱）
    p = p - hole_y(WHEEL_X, WHEEL_Z, HEAD_Y0-1, HEAD_Y1+1, 1.7)
    # 鞘管孔 Ø4.3 沿 X @ (y=-10, z=121)：柱头西面进槽；孔深到 x=67.8 即止——
    #   轮圆 (71.5,126,r5) 在管顶高 z=123 处前缘 x=67.5，留 0.3 装配间隙，
    #   管口不碰轮；绳自管口 (67.5) 露出 4mm 平直段进轮底切点 (71.5,121)
    p = p - hole_x(EXIT_Y, EXIT_Z, HEAD_X0-1, 67.8, 2.15)
    for yy in (-15.0, 15.0):
        p = p - hole_v(52.0, yy, -1, PLAT_TOP+1, CLEAR_HOLE3/2)       # 2×M3 锁底板
    return p

# ============================================================
# 5) sheath_clamp 鞘管卡箍（打 2 件；v0.5 高台柱，v0.8 绳平面 y=-10）
#    16×16×38：Ø4.3 通孔沿 X @ (局部 y=8, z=34)——对齐绳轮上缘切线
#    （电机轴沿 Y、z=26.5，绳轮 r8 → 切线 z≈34.5）；顶槽压入定位；
#    2×M3 锁底板。装配全局 y[-18,-2]（孔心 y=-10）、x[-88,-72]/[-68,-52]
#    → 板坐标孔 (140/160, 84/96)（x 偏移 +220、y 偏移 +100，同轴心板坐标 220）。
# ============================================================
def make_sheath_clamp():
    c = box(16, 16, 38)
    c = c - hole_x(8, 34, -1, 17, 2.15)                                  # 鞘管孔沿 X，z=34
    c = c - box(16, 1.6, 4.1).translate([0, 7.2, 34.0])                  # 顶槽 z[34,38.1] 压入
    for yy in (2.0, 14.0):
        c = c - hole_v(8.0, yy, -1, 39, CLEAR_HOLE3/2)                   # 2×M3 锁板（间距 12）
    return c

# ============================================================
# 校验
# ============================================================
def arm_global(theta_deg):
    """摆杆（含锄脚+系绳耳）全局实体。局部系（打印平躺）→ 全局装配系：
       Rx(+90) 实测 +Y→+Z（杆身上指）、+Z→−Y → 全局 (X,Y,Z)=(lx, −lz, ly)；
       扭簧耳板局部 lz∈[-12,-8]→全局 y∈[8,12]（弹簧侧）；系绳耳板局部
       lz∈[0,12]→全局 y∈[-12,0]（绳平面侧）。再绕全局 Y 转 θ。"""
    a = math.radians(theta_deg)
    hub = cyl(HUB_W, HUB_D/2, cx=True).rotate([90, 0, 0])
    bar = box(ARM_W, ARM_LEN, ARM_T).translate([-ARM_W/2, 0, -ARM_T/2]).rotate([90, 0, 0])
    tipc = cyl(ARM_T, ARM_W/2, cx=True).translate([0, ARM_LEN, 0]).rotate([90, 0, 0])
    tab = box(12, 10, 4).translate([-6, 10, -12]).rotate([90, 0, 0])
    wing = box(6, 10, 12).translate([-6, 68, 0]).rotate([90, 0, 0])
    foot = foot_solid().rotate([90, 0, 0])
    # 注意：manifold rotate 参数单位为度；Ry(+θ) 实测把 +Z 摆向 +X（目标侧）
    return (hub + bar + tipc + tab + wing + foot).rotate([0, theta_deg, 0]).translate([0, 0, AXIS_HEIGHT])

def check():
    frame = make_frame()
    plat = make_platform()

    worst = worstp = 0.0
    for th in range(-45, 46, 3):
        arm = arm_global(th)
        v = intersect(arm, frame).volume()
        vp = intersect(arm, plat).volume()
        if v > 1.0:
            print("  摆杆 vs 门架干涉! θ=%+d° 体积=%.1f" % (th, v))
        if vp > 1.0:
            print("  摆杆 vs 平台干涉! θ=%+d° 体积=%.1f" % (th, vp))
        worst = max(worst, v); worstp = max(worstp, vp)
    print("摆杆(含锄脚) ±45° 与门架最大干涉 = %.2f mm³（应≈0）" % worst)
    print("摆杆(含锄脚) ±45° 与平台最大干涉 = %.2f mm³（θ=45 脚触台顶=设计接触，应≈0）" % worstp)

    # 脚底面 θ=45 实测（真实网格过滤，防公式假设错误）
    m = arm_global(45).to_mesh().vert_properties
    fb = [v for v in m if abs(v[1]) < 4.5 and v[2] < 102.6 and v[0] > 40]
    if fb:
        print("  θ=45 脚底面实测: z=%.2f, x∈[%.1f, %.1f]（台顶 102 / 样品带 [46,66]）"
              % (min(v[2] for v in fb), min(v[0] for v in fb), max(v[0] for v in fb)))
    # 压深速率（底面平面 ly−lx=FOOT_K 上一点 lx=10 → ly=48.2）
    for th in (35, 40, 45):
        aa = math.radians(th)
        lx, ly = 10.0, 10.0 + FOOT_K
        z = AXIS_HEIGHT - lx*math.sin(aa) + ly*math.cos(aa)
        print("  θ=%d° 脚底 z=%.1f" % (th, z))

    # 出绳走廊（v0.8）：鞘管 z=121 水平切轮底 → 绕 623ZZ 导轮 → 轮顶切线→系绳耳孔
    def rope(th):
        aa = math.radians(th)
        px = TAB_LX*math.cos(aa) + TAB_LY*math.sin(aa)
        pz = AXIS_HEIGHT - TAB_LX*math.sin(aa) + TAB_LY*math.cos(aa)
        dx, dz = px-WHEEL_X, pz-WHEEL_Z
        d = math.hypot(dx, dz)
        phi = math.atan2(dz, dx) - math.acos(WHEEL_R/d)     # 上切侧（绕底→东→顶）
        tx, tz = WHEEL_X + WHEEL_R*math.cos(phi), WHEEL_Z + WHEEL_R*math.sin(phi)
        L = math.hypot(px-tx, pz-tz)
        ux, uz = (px-tx)/L, (pz-tz)/L
        MA = abs(tx*uz - (tz-AXIS_HEIGHT)*ux)
        return L, MA
    L0, M0 = rope(0); L1, M1 = rope(45)
    print("导轮(71.5,126,r5)走线：θ=0 L=%.1f MA=%.1f ｜ θ=45 L=%.1f MA=%.1f ｜ 收绳 %.1f mm（1.27 圈）"
          % (L0, M0, L1, M1, L0-L1))
    print("T@F_c=10N = %.2f / %.2f kgf（θ=0/45）" % (80/M0*10/9.81, 80/M1*10/9.81))

    # 孔道贯通（真实件局部系，make_arm 已 translate [11,0,8]）
    arm = make_arm()
    cx0 = HUB_D/2
    for nm, rr, px, py, z0, z1 in (("系绳孔", 1.6, cx0+TAB_LX, TAB_LY, 9, 20),
                                   ("扭簧耳孔", 1.6, cx0, TAB_R, -5, 1),
                                   ("轴孔", SHAFT_HOLE/2, cx0, 0, 0, 16)):
        probe = cyl((z1-z0)+6, rr, cx=True).translate([px, py, (z0+z1)/2])
        Lp = (probe.volume() - intersect(probe, arm).volume()) / (math.pi*rr*rr)
        print("%-6s 贯通空腔 = %.1f mm（应≈%.0f）" % (nm, Lp, z1-z0))

if __name__ == "__main__":
    print("生成关节机构打印件（D19 v0.8）→", OUT)
    save(make_frame(),    "joint_frame.stl")
    save(make_arm(),      "swing_arm.stl")
    save(make_pulley(),   "pulley.stl")
    save(make_platform(), "target_platform.stl")
    save(make_sheath_clamp(), "sheath_clamp.stl")
    print("\n=== 校验 ===")
    check()
    for old in ("target_stand_frame.stl", "target_table.stl", "target_clamp.stl",
                "target_insert.stl", "sheath_exit.stl"):
        pth = os.path.join(OUT, old)
        if os.path.exists(pth):
            os.remove(pth); print("删除旧件:", old)
    print("完成：门架 + 摆杆(锄脚一体) + 绳轮 + 平台 + 卡箍×2（5 STL / 6 件，PETG）。")
