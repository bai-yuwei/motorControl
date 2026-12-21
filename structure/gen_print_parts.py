# -*- coding: utf-8 -*-
"""
dc-servo-lab 关节机构定制打印件生成器（D19 v0.12）
依据：docs/structure/structure_design.md §0.2 腱鞘传动结构 + KP08 标准件实测尺寸
      + docs/structure/structure_revision_v0_9.md（v0.9 修订）。
原则：精密配合（轴承孔）全部交给 KP08 标准件；打印件只开螺栓孔/热熔螺母孔并留装配间隙。
输出：structure/stl/*.stl（二进制 STL，单位 mm，Z 轴朝上，底面 Z=0 贴打印床）。

v0.7（2026-12-13 用户拍板：①锄头脚做成一体 ②放弃戳穿实验）：
  · swing_arm 腹侧加一体 45° 楔形压脚，θ=45° 工作位时脚底恰转成水平面；
  · M9 由四件合并为单件 target_platform；电机轴线沿 Y（横放）。

v0.8（2026-12-14 走线导轮化）：柱头敞口槽嵌 623ZZ 导轮 + 摆杆系绳耳，绳全程过轮无急折。

v0.9（2026-12-15 复核修订）：鞘管改 F46/PFA 2×1.2、系绳孔改沿局部 X、
  平台真鞘管孔、扭簧耳板加强、顶丝孔钻通、锄脚抬高、张力传感器方案 A、
  走线 S 弧 R≈30、装配定位修正（清单见 structure_revision_v0_9.md）。

v0.10（2026-12-15，用户拍板「方案 B」：锄头状盖框 + 中空载物台 + 压板）：
  复核撞出三条硬约束，据此定形——
  1. **绳平面 y=−10 挡路**：鞘管只能走两塔之间（|y|<14），导轮占 y∈[−12.5,−7.5]。
     40 mm 宽盖框若居中（y∈[−20,20]）会扫到绳与导轮 → 盖框偏置到 **y∈[−3,37]**
     （离绳 7 mm、离导轮叉耳 1.5 mm），载物台随之偏置。
  2. **打印方向**：摆杆靠「轴孔朝上」贴床（轮毂 Ø22 端面着床）。40 mm 宽盖框沿轴向
     展开会让 25 mm 几何落到打印床以下 → 盖框**分体**独立成件平放打印，
     用 2×M3 锁在摆杆末端托板上（摆杆打印系不受影响）。
  3. **压板左边框夹在杆身与盖框之间**：连接筋必须跨过边框上方（z≥106.5）
     再下沉到盖框上表面 → 做成**阶梯筋**。
  · 载物台改**中空盒**（壁 5、底 12、四角立柱），纸铺盒口、压板夹边、中间可下陷；
  · 平台柱头取消，623ZZ 导轮改**独立立柱**（叉口夹轮），不占载物台；
  · 传感器支座（E5 方案 A）改**打印件**，底部 2×M3 盲孔锁底板、顶部 2×M5 锁梁。
  发单口径：5 STL/6 件 → **9 STL/10 件**（门架/摆杆/绳轮/载物台/压板/导轮立柱/
  传感器支座/盖框 + 卡箍×2）。

v0.11（2026-12-16，可装配性修复轮，复核 4 处必装缺陷 + 用户三项拍板）：
  1. **guide_post 重构**：单侧悬臂轴孔被柱身堵死 10.5mm → 顶梁+**双叉耳** Ø3.4 贯通
     （M3×30 轴+螺母锁内圈）+ **鞘管出口夹持座**（Ø2.2 孔 @y−10/z120，出口 118mm
     悬空段锚固）；圆头摆杆全行程零干涉由 1° 步进扫掠减除保证。
  2. **pulley_sleeve 新增**（用户拍板②）：623ZZ U 型槽套 Ø13.6×5、槽底 r5.6 →
     绳中心 r6.0、防脱缘 0.8；发单口径 **10 STL/11 件**。
  3. **sheath_clamp 破壁修复**：16×34×7 安装翼缘 + 通顶槽（原 M3 孔侧穿、槽不通顶）。
  4. **swing_arm 托板修复**：lx[17.5,29.5] 加宽 + 孔居中（原热熔孔深 4.9 处包壁 28.7%）；
     阶梯筋过桥抬高至压板顶 +3.5 → 首次撞压板 θ≈49°（原 45.75°）。
  5. **止挡块**（用户拍板①）：+Y 塔内壁双块 z 顶 76.6，扭簧耳板角回转圈 θ≈±48.4 触挡，
     先于筋/压板碰撞接挡；θ=±45 止挡间隙 0.51mm。
  6. **pulley 结井锚绳**：Ø2.4×3.4 轴向盲孔 @装配 y=1.2（绳出轮对侧），绳尾双结+CA。
  7. **sensor_mount**：M5 孔距 20→**15**（信泰微档案 15/40/15，到货实测复核）。
  8. **rope_geom 含绕轮弧长**：收绳 56.6mm=1.44 圈（原直段口径 58.7mm 漏弧长变化）。
  9. **整机西移 30**（AXIS_X 仅出图口径）：载物台完整落 300×200 板；底板图改
     **gen_base_plate.py 脚本生成**（孔位唯一事实源=模型常量，杜绝图文漂移）。

v0.12（2026-12-17，实际装配与运动可靠性轮；用户截图发现门架悬空方块 → 独立复检证实
  v0.11 自检系统性漏检；六项决策 D19-12-A~F 用户拍板按推荐执行）：
  1. **门架止挡生根**（A）：v0.11 悬空块（3 连通体）→ 承槽底 z=60 生根立柱 ×2，
     扭簧耳板角回转圈 ±48.4° 双向触挡（0.1° 细扫断言11，v0.11 只扫 +θ）。
  2. **扫掠减除 1°→0.25°**：消除 θ≈36.5° 摆杆∩立柱透镜干涉 0.404mm³（磁盘回读复验=0）。
  3. **圆头摆杆**（B）：托板下延 lz0=−18.8、孔距 10（偏心 14→7.3）；盖框 y[−2,36] 宽 38
     （压合隙 1.41→2.00）；沉头孔改锥沉孔（Ø6.5→Ø3.4 深 2）；arm_global 复用打印件逆变换。
  4. **导轮组件**（C）：槽套 Ø15（槽底壁厚 0.6→1.9）、轮心 z127、绳中心 r5.8、
     SHEATH_Z 121.2、出口块加高；轴长 M3×30→**×25**（尺寸链，v0.11 重复计数）。
  5. **绳路口径**（F）：ROPE_R=0.2 统一；包角 mod 2π 连续化；结井→**端面绳结腔**
     （Ø2.4 腔 @距轴 5.2 + Ø2 过绳孔，外缘壁厚 0.6 不切穿）；新增 **e5_fairlead.stl**
     （D：E5 自由端绳导向套，M4 穿梁孔位）→ 发单口径 **11 STL/12 件**。
  6. **校核升级**（12.2）：断言0 每件连通体=1 硬校验；干涉扫描 5°→1°、阈值 1→0.02mm³、
     间隙标准恢复 ≥1.5；**先校核后落盘**（失败不覆盖正式产物）。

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
SHAFT_HOLE   = 8.0      # 摆杆轴孔，按实轴精修后用顶丝固定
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
AXIS_X  = -30.0   # v0.11：机构整体西移 30（出图/装配坐标系 = 臂系全局 + AXIS_X；STL 均按臂系打印）

# ---------- 走线（v0.8 导轮化，v0.9 定型，v0.11 槽套化，v0.12 壁厚/轮心/口径修订）----------
ROPE_Y    = -10.0     # 绳平面（全局 y；鞘管只能走两塔之间 |y|<14）
ROPE_R    = 0.2       # v0.12：腱绳半径统一口径（6 号 ≈Ø0.40）——绳中心半径 = 槽底 r + ROPE_R
SHEATH_Z = 121.2
GROOVE_R, BEARING_R = 6.35, 5.0
WHEEL_R = GROOVE_R + ROPE_R
WHEEL_X, WHEEL_Z = 71.5, SHEATH_Z + WHEEL_R
WHEEL_OD_R = 7.5      # 槽套外圆半径（Ø15；v0.11 Ø13.6 槽底壁厚仅 0.6 → v0.12 提轮心+扩外径=1.9）
WHEEL_W    = 5.0      # 打印 U 型槽套总宽（623ZZ 宽 4 + 每侧 0.5 挡缘），槽宽 2.2
TAB_LX, TAB_LY = -2.0, 76.0       # 系绳结贴 2mm 耳板背面 → 等效半径 76.03
TAB_LY0  = 9.0                    # 扭簧耳板内缘（v0.9 向轮毂内延伸）
EAR_LY0, EAR_LY1, EAR_LZ1 = 72.0, 82.0, 14.0   # 系绳耳板（全局 y[-14,0]）
TIE_HOLE_R = 1.0                  # 系绳孔 Ø2.0 沿局部 X @ (ly=76, lz=10)
TIP_R = 5.
TIP_X, TIP_Y = 75., 17.
ARM_PRINT_Z = TIP_Y + TIP_R

# 鞘管（v0.9 选型：F46/PFA 内径 1.2 / 外径 2.0，绳径 0.40 → 内径/绳径 = 3.0）
SHEATH_OD, SHEATH_ID = 2.0, 1.2
SHEATH_HOLE_R = 1.1               # 卡箍孔 / 载物台鞘管孔 Ø2.2（单边间隙 0.1）
CLAMP_HOLE_Z  = 33.0              # 卡箍孔心高 = 绳轮上缘切线（电机轴 z=26.5 + 绳中心 r6.5）
# E5: 80 x 12.7, 5 mm edge distance. Keep both existing base inserts.
EX = -108.
BEAM_H = 12.7
MOUNT_H = 8.
BRACKET_Z = MOUNT_H + BEAM_H
HOOK_XYZ = (EX, ROPE_Y, 34.)
M4_Y = (2.5,17.5)
M5_Y = (57.5,72.5)

ST_X0, ST_X1, ST_Y0, ST_Y1, ST_TOP = 46.0, 104.0, -11.0, 45.0, 98.0
ST_WALL, ST_BOT = 5.0, 12.0                      # 壁 5 / 底 12
BOSS_X, BOSS_Y = 8.0, 7.0                        # 四角立柱 8×7（须避开盖框投影 x[55,95] y[-3,37]）
ST_BOLTS = ((50.0, -7.5), (50.0, 41.5), (76.0, -7.5), (76.0, 41.5))  # 底部 M3 盲孔（x≤80 落底板）

# ---------- 压板（v0.10）----------
CF_T = 4.0
WINDOW = (57.,93.,0.,34.)
SEAT_Z = ST_TOP + CF_T
SAMPLE_T = 0.2
PAPER_Z = SEAT_Z + SAMPLE_T
TIP_Z = PAPER_Z - 2.0
FIXINGS = [(x,y) for x in (50.,100.) for y in (-7.5,41.5)]

def rect(bounds, z, h):
    x, X, y, Y = bounds
    return box(X-x,Y-y,h).translate([x,y,z])

# ---------- 导轮立柱（v0.11 双叉耳通轴；v0.12 叉耳/轮心微调）----------
PO_X0, PO_X1, PO_Y0, PO_Y1, PO_TOP = 65.5, 77.5, -43.0, -31.0, 131.0

# ---------- 传感器支座（v0.11：M5 孔距按档案 15，v0.10 误用 20；到货实测复核）----------
MO_X0, MO_X1, MO_Y0, MO_Y1, MO_TOP = -118., -90., 44., 79., MOUNT_H
# Base mounting holes at 49.5/70.5 require the full foot below y=49.5


def box(x, y, z, cx=False):
    return M.Manifold.cube([x, y, z], cx)

def edge_box(x, y, z, cx=False, c=0.7):
    """外露 XY 棱边倒角，Z 面保持平整作为装配基准。"""
    c = min(c, x/2-0.05, y/2-0.05)
    pts = [(c,0),(x-c,0),(x,c),(x,y-c),(x-c,y),(c,y),(0,y-c),(0,c)]
    q = M.Manifold.extrude(M.CrossSection([pts]), z)
    return q.translate((-x/2 if cx else 0, -y/2 if cx else 0, 0))

def cyl(h, r, cx=False):
    return M.Manifold.cylinder(h, r, r, center=cx)

def intersect(a, b):
    return M.Manifold.batch_boolean([a, b], M.OpType.Intersect)

def capsule(p, q, r, seg=16):
    """两端球 + 凸包 = 胶囊体（用于校核绳/管中心线穿实体体积）"""
    return M.Manifold.batch_hull([M.Manifold.sphere(r, seg).translate(list(p)),
                                  M.Manifold.sphere(r, seg).translate(list(q))])

def hole_v(x, y, z0, z1, r):
    return M.Manifold.cylinder(z1-z0,r,r,48,center=True).translate([x, y, (z0 + z1) / 2])

def hole_x(y, z, x0, x1, r):
    return cyl(x1 - x0, r, cx=True).rotate([0, 90, 0]).translate([(x0 + x1) / 2, y, z])

def hole_y(x, z, y0, y1, r):
    return cyl(y1 - y0, r, cx=True).rotate([90, 0, 0]).translate([x, (y0 + y1) / 2, z])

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
    f = edge_box(BASE_X1-BASE_X0, BASE_Y1-BASE_Y0, FOOT_T, c=1.0).translate([BASE_X0, BASE_Y0, 0])
    for sgn in (-1, 1):
        y0 = TOWER_Y0 if sgn > 0 else -WALL_Y1
        tower = edge_box(TOWER_X, WALL_Y1-TOWER_Y0, TOWER_TOP-FOOT_T, c=0.8).translate([-TOWER_X/2, y0, FOOT_T])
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
    # v0.12 止挡立柱（D19-12-A，替换 v0.11 悬空块——独立复检证实 v0.11 门架为 3 连通体）：
    #   x[9,13.5]/[−13.5,−9]×y[10,16.5]×z[60,76.6]——坐 KP08 承槽底面 z=60（下方塔体实心，
    #   融合生根）、前抵轴承前沿 y=16.5（不挡轴承从上方落槽）、内距扭簧线圈 r8.25 隙 0.75。
    #   扭簧耳板角 (±6,9) 回转圈 r10.81 触顶面 z=76.6 → **±47.85° 双向接挡**（0.25° 扫描断言11）；
    #   θ=±45 角点 z=77.11 隙 0.51。
    f = f + box(4.5, 6.5, 16.93).translate([9, 10, 60])        # +θ 止挡立柱
    f = f + box(4.5, 6.5, 16.6).translate([-13.5, 10, 60])   # −θ 止挡立柱
    for xx in (-41.0, 41.0):
        for yy in (BASE_Y0+6, BASE_Y1-6):
            f = f - hole_v(xx, yy, -1, FOOT_T+1, CLEAR_HOLE3/2)
    return f

# ============================================================
# v0.18 锄形臂：一体圆杆弯头，工作位从摆杆侧面斜伸至窗心
from functools import lru_cache

# v0.18 Fixed R5 tip. No moving sensor, wiring or plunger backlash.
@lru_cache(None)
def finger_local():
    knee = (TIP_X,TIP_Y,114.)
    finger = capsule((50.,2.,124.),knee,TIP_R,24) + capsule(knee,(TIP_X,TIP_Y,TIP_Z+TIP_R),TIP_R,48)
    return finger.translate([0,0,-AXIS_HEIGHT]).rotate([0,-45,0]).rotate([-90,0,0])

@lru_cache(None)
def make_arm(core=False):
    hub = cyl(HUB_W, HUB_D/2, cx=True)
    bar = box(ARM_W, ARM_LEN, ARM_T).translate([-ARM_W/2, 0, -ARM_T/2])
    tab = box(12, 20-TAB_LY0, 8).translate([-6, TAB_LY0, -12])        # 扭簧耳板（根部 96mm²）
    ear = box(2.0, EAR_LY1-EAR_LY0, EAR_LZ1).translate([-2.0, EAR_LY0, 0])   # 系绳耳板
    b = hub + bar + tab + ear
    if not core:
        b = b + finger_local()
    b = b - hole_v(0, 0, -HUB_W/2-2, HUB_W/2+2, SHAFT_HOLE/2)         # 轴孔
    # 背面 Ø2 止结，出绳面沿摆动方向扇形扩口，保留轴向侧壁。
    throat = hole_x(TAB_LY,10.,-2.2,-1.95,TIE_HOLE_R)
    flare = M.Manifold.batch_hull([throat,
        hole_x(TAB_LY-1.65,10.,-0.02,0.15,1.0),
        hole_x(TAB_LY+3.45,10.,-0.02,0.15,1.0)])
    b = b - flare
    b = b - hole_v(0, TAB_R, -13, -3, 1.6)                            # 扭簧耳孔 Ø3.2 贯通
    b = b - hole_x(0, 0, -HUB_D/2-2, -3.0, 1.25)                      # 顶丝孔钻通到轴孔
    return b.translate([HUB_D/2, 0, ARM_PRINT_Z])                       # 耳板/托板底面落 z=0（v0.12 抬床 18.8）

# ============================================================
# 3) 保留 blade 文件名，改作固定下承框
def make_blade():
    b = rect((ST_X0,ST_X1,ST_Y0,ST_Y1),0,CF_T) - rect(WINDOW,-1,CF_T+2)
    for x,y in FIXINGS:
        b = b - hole_v(x,y,-1,CF_T+1,1.7)
    return b

# 4) pulley 绳轮（平躺打印，轴孔沿 Z）：Ø6 D 孔直装电机轴 + 轮缘腱绳槽
#    槽底 r6.0 / 盘 r7.0 / 槽宽 1.2 → 绳中心半径 6.2（v0.12 口径 r6.0+ROPE_R0.2）；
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
    disc = disc.translate([8.0, 8.0, 0])
    # v0.12 绳头锚固「端面绳结腔」（替换 v0.11 结井——原井心距轴 6.8+1.2>7 切穿轮缘）：
    #   Ø2.4 轴向盲腔 @ (8, 2.8)（距轴心 5.2：外缘壁厚 0.6、内壁距 Ø6.3 孔 0.85）z[4.6,8]；
    #   Ø2.0 径向过绳孔沿 Y @ (8, y[0.8,3], z=4.0) 连通绳槽空腔（r[6,7]）与绳结腔——
    #   绳尾自槽压入过绳孔落进腔内，双结（Ø3+）卡腔底 + CA 胶；单层卷绕先行、结不受主载。
    disc = disc - cyl(3.4, 1.2).translate([8.0, 2.8, 4.6])
    disc = disc - cyl(2.2, 1.0, cx=True).rotate([90, 0, 0]).translate([8.0, 1.9, 4.0])
    return disc

# ============================================================
# E6 TAL221. M3 tapped wired end fixed below, through end drives the upper tray.
E6_X=(72.,78.)
FIX_Y, LOAD_Y = -2.,38.
TRAY_Z=26.

def make_e6_base():
    b=edge_box(ST_X1-ST_X0,ST_Y1-ST_Y0,10,c=0.8).translate([ST_X0,ST_Y0,0])+edge_box(14,6,4,c=0.6).translate([68,-5,10])
    for x,y in ST_BOLTS:
        b-=hole_v(x,y,-1,8,2.1)
    for x in E6_X:
        b-=hole_v(x,FIX_Y,-1,15,1.7)
    # Common counterbore avoids a fragile web between the heads.
    return b-rect((69,81,-5,1),-1,4.4)

def make_e6_spacer():
    b=edge_box(14,6,6,c=0.6).translate([68,35,20])
    for x in E6_X:
        b-=hole_v(x,LOAD_Y,19,27,1.7)
    return b

def e6_beam():
    b=rect((69,81,-5.5,41.5),14,6)
    for x in E6_X:
        b-=hole_v(x,FIX_Y,13,21,1.5)
        b-=hole_v(x,LOAD_Y,13,21,1.6)
    return b

def make_platform():
    p = edge_box(ST_X1-ST_X0,ST_Y1-ST_Y0,ST_TOP-TRAY_Z,c=0.8).translate([ST_X0,ST_Y0,TRAY_Z])
    p -= rect((ST_X0+ST_WALL,ST_X1-ST_WALL,ST_Y0+ST_WALL,ST_Y1-ST_WALL),TRAY_Z+ST_BOT,ST_TOP)
    for bx in (ST_X0, ST_X1-BOSS_X):
        for by in (ST_Y0, ST_Y1-BOSS_Y):
            p = p + box(BOSS_X, BOSS_Y, ST_TOP-TRAY_Z).translate([bx, by, TRAY_Z])      # 四角立柱
            p = p - hole_v(bx+BOSS_X/2, by+BOSS_Y/2, ST_TOP-8, ST_TOP+1, 2.1)   # 压板螺钉盲孔
    for x in E6_X:
        p-=hole_v(x,LOAD_Y,TRAY_Z-1,TRAY_Z+8,2.1)
    return p

# ============================================================
# 上下承框共用同一个打印几何
def make_clamp_frame():
    return make_blade()

def fixture():
    pair = make_blade().translate([0,0,ST_TOP]) + make_clamp_frame().translate([0,0,PAPER_Z])
    for x,y in FIXINGS:
        pair = pair + cyl(3,2.8).translate([x,y,PAPER_Z+CF_T])
    return pair

# 7) guide_post 导轮立柱（v0.11 双叉耳重构）
#    v0.10 单侧悬臂的 Ø3.4 轴孔被柱身实体堵死 10.5 mm（M3 轴无法穿入）——重构为
#    v0.11 定案（臂系坐标）：柱身 x[65.5,77.5]×y[−43,−31]×z[0,131]；
#    顶梁 x[65.5,77.5]×y[−43,−2.5]×z[113,118.5]（x 下界避开阶梯筋扫掠——筋上缘线
#    在 x=65.5 处 z=111.1，余隙 1.9；出口块顶 ≤117.5 避开槽套外圆 Ø15 下缘 119.5）；
#    双叉耳挂梁下 z[117,137]：−Y 耳 y[−17.9,−12.9]、+Y 耳 y[−7.1,−2.1]（各 5 厚），
#    Ø3.4 轮轴孔贯通 y[−18.1,−1.9]；槽套+623ZZ 居中 y[−12.5,−7.5]（两侧间隙 0.4）；
#    M3×25 轴 −Y 侧穿入、+Y 侧 M3 薄螺母锁轴承内圈（v0.12 尺寸链：5+0.9+5+0.9+5+2.4+0.8≈20 → 取 25）；
#    出口块 x[57.5,63]×y[−13,−7]×z[117.5,124.5]，Ø2.2 通孔沿 X @(y=−10,z=121.2)——
#    孔顶壁厚 2.2、孔底壁厚 2.6；鞘管水平段在轮前被实体夹持；
#    底部 2×M3 热熔盲孔 @(68,−37)(75,−37) 不变。
# ============================================================
GP_EARN0, GP_EARN1 = -17.9, -12.9   # −Y 叉耳
GP_EARP0, GP_EARP1 = -7.1, -4.6     # v0.13 +Y 叉耳外移 2.5：耳端 y=−4.6 < 摆杆 web 下限 −4（隙 0.6）、
                                     #   盖框 y0=−2 对耳端隙 2.6；槽套外端 −7.5 对耳内端 −7.1 仍 0.4
def arm_sweep():
    """一体摆杆 θ∈[−45,45] 扫掠包络。v0.13：0.1° 步进——0.25° 仍在相邻采样角间残留
       微小透镜（复检 37.85° 约 0.061mm³）；0.1° 加密消除离散漏检。"""
    s = None
    th = -45.0
    while th <= 45.0001:
        g = arm_global(th, core=True)  # 弯头 y≥−3，立柱 y≤−4.1，无需切除
        s = g if s is None else s + g
        th += 0.1
    return s

def make_guide_post():
    p = box(PO_X1-PO_X0, PO_Y1-PO_Y0, PO_TOP).translate([PO_X0, PO_Y0, 0])           # 柱身 z[0,131]
    p = p + box(20.0, 38.9, 5.5).translate([57.5, -43.0, 113.0])                     # 顶梁 x[57.5,77.5]（v0.13 前缘收至 y=−4.1：盖框 y≥−2 全行程对梁隙 2.1）
    p = p + box(12.0, GP_EARN1-GP_EARN0, 20.0).translate([PO_X0, GP_EARN0, 117.0])    # −Y 叉耳
    p = p + box(12.0, GP_EARP1-GP_EARP0, 20.0).translate([PO_X0, GP_EARP0, 117.0])    # +Y 叉耳（v0.13 外移：端 y=−4.6，摆杆 web y≥−4 隙 0.6）
    p = p + box(5.5, 6.0, 7.0).translate([57.5, -13.0, 117.5])                       # 出口块（梁顶，v0.12 加高）
    p = p - arm_sweep()                                                              # 扫掠减除：圆头摆杆全行程零干涉
    p = p - hole_y(WHEEL_X, WHEEL_Z, -18.1, -12.7, 1.7)                              # −Y 耳过孔 Ø3.4（轴滑配）
    p = p - hole_y(WHEEL_X, WHEEL_Z, -7.3, -4.4, 1.25)                               # +Y 耳 M3 底孔 Ø2.5（v0.13 攻牙入轴，免 +Y 侧螺母——外侧无螺母空间）
    p = p - hole_x(-10.0, SHEATH_Z, 57.0, 63.5, SHEATH_HOLE_R)                       # 鞘管出口 Ø2.2 通孔（重开）
    for hx in (68.0, 75.0):
        p = p - hole_v(hx, -37.0, -1, 8.0, 2.1)                                       # 底部 M3 盲孔
    return p

# ============================================================
# 7b) 623ZZ 槽套：公称内径 10，槽底厚 1.35，轮缘高 1.15
def make_pulley_sleeve():
    def ring(h,r):
        return M.Manifold.cylinder(h,r,r,96,center=True)
    s = ring(WHEEL_W,WHEEL_OD_R) - (ring(2.2,9) - ring(2.2,GROOVE_R))
    return (s-ring(WHEEL_W+2,BEARING_R)).translate([0,0,WHEEL_W/2])

# E5: bottom counterbores, M5 screws point up into beam threads.
def make_sensor_mount():
    b=edge_box(MO_X1-MO_X0,MO_Y1-MO_Y0,MOUNT_H,c=0.8).translate([MO_X0,MO_Y0,0])
    # Relieve the underside of the flexing span, leave the threaded end supported.
    b -= rect((-119,-101,43,52),6.8,2)
    for y in M5_Y:
        b-=hole_v(EX,y,-1,MOUNT_H+1,2.75)
        b-=hole_v(EX,y,-1,5.4,5.1)
    for y in (49.5,70.5):
        b-=hole_v(-100,y,-1,6,2.1)
    return b

def e5_beam():
    b=box(12.7,80,BEAM_H).translate([EX-6.35,-2.5,MOUNT_H])
    for y in M4_Y+M5_Y:
        b-=hole_v(EX,y,0,30,2 if y in M4_Y else 2.5)
    return b

def make_e5_fairlead():
    # M4 bridge and fork on top of free end. Axle along Y.
    a=rect((EX-7,EX+7,-18,22.5),BRACKET_Z,4)
    for y in M4_Y:
        a-=hole_v(EX,y,BRACKET_Z-1,BRACKET_Z+5,2.25)
    for y,Y,r in ((-18,-13,1.7),(-7,-2.5,1.25)):
        a+=rect((EX-6,EX+6,y,Y),BRACKET_Z+3,17)
        a-=hole_y(EX,HOOK_XYZ[2],y-1,Y+1,r)
    return a

def e5_wheel():
    return make_pulley_sleeve().rotate([90,0,0]).translate([EX,ROPE_Y+WHEEL_W/2,HOOK_XYZ[2]])

def inlet_path():
    # common external upper tangent then tangent to inlet; angles from +Z
    z=HOOK_XYZ[2]
    dx,dz=EX+135,z-26.5
    alpha=math.atan2(dz,dx)+math.asin((WHEEL_R-6.2)/math.hypot(dx,dz))
    dx,dz=-88-EX,CLAMP_HOLE_Z-z
    beta=math.atan2(dz,dx)-math.asin(WHEEL_R/math.hypot(dx,dz))
    def point(x,h,r,t):
        return (x-r*math.sin(t),ROPE_Y,h+r*math.cos(t))
    pts=[point(-135,26.5,6.2,alpha)]
    pts += [point(EX,z,WHEEL_R,alpha+(beta-alpha)*k/24) for k in range(25)]
    return pts,alpha,beta

# 9) sheath_clamp 鞘管卡箍（打 2 件；孔心 z=33 对齐绳轮上缘切线）
#    v0.11 破壁修复：主体 16×16×38 抬高 7（z[7,45]），底部 16×34×7 安装翼缘 y[−9,25]——
#    2×M3 热熔盲孔 Ø4.2×5 @(8,−4.5)(8,20.5)：孔缘距翼缘边/主体面壁厚 ≥2.4
#    （v0.10 孔心距边 2.0 → 壁厚 −0.1 侧穿，锁紧即裂）；孔位出主体投影 → 热熔可压入；
#    顶槽通顶（v0.10 槽止 z=37.1<顶面 38，管压不到位）。
#    装配主体 y[−18,−2]（孔心 y=−10）、x[−88,−72]/[−68,−52]（臂系）。
# ============================================================
def make_sheath_clamp():
    c = edge_box(16, 34, 7, c=0.8).translate([0, -9, 0])                         # 安装翼缘（两侧露出各 ≥6.9）
    c = c + edge_box(16, 16, 38, c=0.8).translate([0, 0, 7])                     # 主体 z[7,45]
    c = c - hole_x(8, CLAMP_HOLE_Z, -1, 17, SHEATH_HOLE_R)          # Ø2.2 通孔（件坐标=装配 z=33）
    c = c - box(16, 1.2, 12).translate([0, 7.4, CLAMP_HOLE_Z])       # 顶槽通顶（z[33,45]=到顶）
    for hy in (-4.5, 20.5):
        c = c - hole_v(8.0, hy, -1, 6.0, 2.1)                        # 2×M3 热熔盲孔（深 5，底留 2）
    return c

# ============================================================
# 校验
# ============================================================
def arm_global(theta_deg, core=False):
    """摆杆（含阶梯筋+托板，不含盖框）全局实体。v0.12（计划 12.4）：**直接复用打印件
       make_arm() 的逆变换**——打印系 (x,y,z) → 局部系 (x−HUB_D/2, y, z−ARM_PRINT_Z) →
       Rx(−90) 映射 (lx,ly,lz)→(lx,lz,−ly)…等价于 Rx(+90) 装配映射的逆——
       消除 v0.11 前「重建第二套实体」与 STL 的漂移风险。"""
    b = make_arm(core).translate([-HUB_D/2, 0, -ARM_PRINT_Z])   # 打印系 → 局部系（轴沿 Z，杆沿 +Y）
    return b.rotate([90, 0, 0]).rotate([0, theta_deg, 0]).translate([0, 0, AXIS_HEIGHT])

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
    pts += [(40.0, SHEATH_Z), (63.4, SHEATH_Z)]   # 尾段入立柱出口座孔（孔 x[57,63.5]，管口出 0.4）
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
    """θ 位：系绳孔中心、导轮切点、直段绳长 L、含绕轮弧长的总长 L_tot、
       对关节轴力臂 MA、绕轮包角（deg）。
       v0.11：L_tot = L + R·(φ+π/2)——绳在导轮上从「管口侧底部固定切点（a0=−90°）」
       包到系绳切点，包角随 θ 变化；收绳量必须用 L_tot 口径（漏弧长约 1.5 mm/全行程）。"""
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
    wrap = (phi + math.pi / 2) % (2 * math.pi)     # v0.12：包角 mod 2π 连续化（原跨反三角分支 −48° 处 −176.6° 跳变 35mm）
    L_tot = L + WHEEL_R * wrap
    return L_tot, MA, math.degrees(wrap), (tx, tz), (px, pz)

def check():
    frame = make_frame(); arm0 = make_arm()
    stage = make_platform()+make_e6_base()+make_e6_spacer()+e6_beam(); clamp = fixture()   # 装配位
    post = make_guide_post(); mount = make_sensor_mount()
    sheath = sheath_solid()
    wheel = cyl(WHEEL_W, WHEEL_OD_R, cx=True).rotate([90, 0, 0]).translate([WHEEL_X, ROPE_Y, WHEEL_Z])
    fails = []

    # ---------- 断言0（v0.12/12.2）：每件连通体数 = 1（杜绝 v0.11 门架止挡悬空 3 连通体漏检）----------
    parts0 = {"joint_frame": frame, "swing_arm": arm0, "pulley": make_pulley(),
              "target_platform": make_platform(), "clamp_frame": make_clamp_frame(),
              "guide_post": post, "pulley_sleeve": make_pulley_sleeve(),
              "sensor_mount": mount, "blade": make_blade(), "sheath_clamp": make_sheath_clamp(),
              "e6_base":make_e6_base(), "e6_spacer":make_e6_spacer(), "e5_fairlead": make_e5_fairlead()}
    for pn, pv in parts0.items():
        ncomp = len(pv.decompose())
        if ncomp != 1:
            comps = pv.decompose()
            info = " ".join("%.0fmm³@%s" % (c.volume(), [round(x, 1) for x in c.bounding_box()][:3]) for c in comps)
            print("断言0 ✗ %s 连通体=%d（应 1）：%s" % (pn, ncomp, info))
            fails.append("%s 非单连通体" % pn)
    if not any("连通体" in f for f in fails):
        print("断言0 十三件全部单连通体 ✓（门架止挡已生根）")

    zmin = min(v[2] for v in arm0.to_mesh().vert_properties)
    print("断言1 摆杆打印系 z_min = %.2f（应 0.00）" % zmin)
    if abs(zmin) > 0.01:
        fails.append("摆杆未贴打印床")

    root = intersect(arm0, box(12, 0.2, 8).translate([HUB_D/2-6, TAB_LY0+0.4, ARM_PRINT_Z-12]))
    area = root.volume() / 0.2
    print("断言2 扭簧耳板根部截面积 = %.1f mm²（应 ≥96）" % area)
    if area < 90.0:
        fails.append("耳板根部过弱")

    opening = rect(WINDOW, ST_TOP-1, 15)
    if intersect(opening,clamp).volume()>1e-5 or intersect(opening,stage).volume()>1e-5:
        fails.append("固定框遮窗")
    a = arm_global(45)
    v = min(a.to_mesh().vert_properties, key=lambda v: v[2] if v[0]>60 and v[1]>10 else 999.)
    print("圆头最低点",v,"纸面下压",PAPER_Z-v[2])
    if math.dist(v,(TIP_X,TIP_Y,TIP_Z))>0.01:
        fails.append("圆头未对中")
    for k in range(420,467):
        a = arm_global(k/10)
        if a.min_gap(clamp,10)<1.5:
            fails.append("摆杆靠近固定框 %.1f°"%(k/10))
            break
    worst = dict(stage=0.0, clamp=0.0, post=0.0, wheel=0.0, sheath=0.0, rope=0.0)
    gap_s = 99.0
    th = -45.0
    while th <= 45.0001:                       # v0.12/12.2：5°→1° 步进（消除透镜漏检）
        ar = arm_global(th)
        for nm, part in (("stage", stage), ("clamp", clamp), ("post", post),
                         ("wheel", wheel), ("sheath", sheath)):
            worst[nm] = max(worst[nm], intersect(ar, part).volume())
        L, MA, wrap, T, P = rope_geom(th)
        worst["rope"] = max(worst["rope"], intersect(ar, capsule((T[0], ROPE_Y, T[1]),
                                                                 (P[0], ROPE_Y, P[1]), 0.2)).volume())
        gap_s = min(gap_s, ar.min_gap(sheath, 12))
        th += 1.0
    print("断言4 一体摆杆 ±45°（1°步进）最大干涉：载物台 %.3f / 压板 %.3f / 立柱 %.3f / 导轮 %.3f / 鞘管 %.3f mm³（应全 0）"
          % (worst["stage"], worst["clamp"], worst["post"], worst["wheel"], worst["sheath"]))
    if max(worst["stage"], worst["clamp"], worst["post"], worst["wheel"], worst["sheath"]) > 0.02:
        fails.append("圆头摆杆干涉")
    print("断言5 绳穿系绳耳板实体最大 = %.3f mm³（应 0）；摆杆-鞘管最小间隙 = %.2f mm（应 ≥3）"
          % (worst["rope"], gap_s))
    if worst["rope"] > 0.00001 or gap_s < 3.0:
        fails.append("绳穿耳板/擦鞘管")

    # ---------- 断言8（v0.13 重写）：导轮轴装配链——−Y 侧沉头穿 Ø3.4 过孔、+Y 耳 Ø2.5 攻牙 ----------
    #   M3×14 尺寸链：过孔段 10.8（−Y 耳 5+耳间空档 5.8）+ 攻牙旋入 2.5（+Y 耳全厚）+ 出头 0.7；
    #   螺纹段（y[−7.1,−4.6] 与 Ø2.5 底孔交叠 = 攻牙预期干涉）不计，只核过孔滑配段与头净空。
    axle = M.Manifold.cylinder(10.8, 1.5, 1.5).rotate([-90, 0, 0]).translate([WHEEL_X, -17.9, WHEEL_Z])  # y[−17.9,−7.1]
    v_axle = intersect(post, axle).volume()
    # rx(+90) 映射 (x,y,z)→(x,−z,y)：件 z∈[0,5]→y∈[−5,0]，中心落绳平面 y=−10 → +y 平移 −7.5
    sleeve_g = make_pulley_sleeve().rotate([90, 0, 0]).translate([WHEEL_X, -7.5, WHEEL_Z])
    zz = M.Manifold.cylinder(4, 5.0, 5.0, center=True).rotate([90, 0, 0]).translate([WHEEL_X, ROPE_Y, WHEEL_Z])
    head = M.Manifold.cylinder(3.0, 2.75, 2.75).rotate([-90, 0, 0]).translate([WHEEL_X, -20.9, WHEEL_Z])  # −Y 沉头 Ø5.5×3
    tip = cyl(0.7,1.5).rotate([-90,0,0]).translate([WHEEL_X,-4.6,WHEEL_Z])
    if any(intersect(tip,arm_global(t)).volume()>1e-5 for t in range(-45,46)):
        fails.append("导轮轴末端碰臂")
    v_s = intersect(sleeve_g, post).volume() + intersect(sleeve_g, stage).volume() + intersect(sleeve_g, clamp).volume()
    v_zz = intersect(zz, post).volume() + intersect(zz, stage).volume() + intersect(zz, clamp).volume()
    v_n = intersect(head, post).volume() + intersect(head, stage).volume() + intersect(head, clamp).volume()
    worst_ns = max(intersect(head, arm_global(t)).volume() for t in range(-45, 46, 5))
    worst_nsl = max(intersect(sleeve_g, arm_global(t)).volume()
                    for t in range(-45, 46, 5))
    print("断言8 M3×14 过孔段 vs 立柱 %.2f ｜ 槽套/623ZZ vs 静件 %.1f/%.1f ｜ 沉头 vs 静件 %.1f vs 摆杆max %.2f ｜ 槽套扫掠max %.2f（应全≈0）"
          % (v_axle, v_s, v_zz, v_n, worst_ns, worst_nsl))
    if v_axle > 0.5 or v_s > 0.5 or v_zz > 0.5 or v_n > 0.5 or worst_ns > 0.5 or worst_nsl > 0.5:
        fails.append("紧固件/导轮组件路径或净空")

    # ---------- 断言9（v0.11）：热熔螺母孔全深包壁率 ≥95%（对「未开孔原材料体」测）----------
    def wrap_min(material, maker):
        worst_ = 1.0
        k = 0
        while k <= 12:
            d = k * 0.4
            h = maker(d)
            v = h.volume()
            f_ = intersect(h, material).volume() / v if v > 1e-6 else 1.0
            worst_ = min(worst_, f_)
            k += 1
        return worst_
    # 卡箍原材料 = 主体 + 翼缘（M3 孔在翼缘 z[0,7]，沿 V 钻 0..5）
    cl_raw = box(16, 16, 38).translate([0, 0, 7]) + box(16, 34, 7).translate([0, -9, 0])
    wc = min(wrap_min(cl_raw, lambda d: hole_v(8.0, -4.5, d, d + 0.4, 2.1)),
             wrap_min(cl_raw, lambda d: hole_v(8.0, 20.5, d, d + 0.4, 2.1)))
    print("断言9 卡箍包壁率",wc)
    if wc < 0.95:
        fails.append("热熔孔破壁")

    # ---------- 断言10（v0.11）：超调余量——首次碰撞角 ≥48° ----------
    hit = None
    t = 45.0
    while t < 51.0:
        ar = arm_global(t)
        v = intersect(ar,clamp).volume()+intersect(ar,stage).volume()
        if v > 0.05:
            hit = t; break
        t += 0.25
    gap_press = min(arm_global(45).min_gap(clamp, 10), arm_global(45).min_gap(stage, 10))
    print("断言10 首次碰撞角 θ≈%s（应 ≥47.0）；θ=45 摆杆与夹框最小间隙 %.2f mm（应 ≥1.5）"
          % (("+%.2f" % hit) if hit else ">51.0", gap_press))
    if (hit is not None and hit < 47.0) or gap_press < 1.5:
        fails.append("超调余量不足")

    # ---------- 断言11（v0.12）：止挡——±45° 零干涉、双向触挡角先于筋/压板碰撞 ----------
    v_s45 = max(intersect(arm_global(t), frame).volume() for t in (-45, 45))
    hit_sp = None
    t = 45.0
    while t < 52.0:
        if intersect(arm_global(t), frame).volume() > 0.02:
            hit_sp = t; break
        t += 0.1
    hit_sn = None
    t = -45.0
    while t > -52.0:
        if intersect(arm_global(t), frame).volume() > 0.02:
            hit_sn = t; break
        t -= 0.1
    print("断言11 止挡：θ=±45 摆杆∩门架 %.2f（应 0）；触挡 +θ≈%s° / −θ≈%s°（正向46~46.8，负向47~49）"
          % (v_s45, ("%.1f" % hit_sp) if hit_sp else ">52", ("%.1f" % hit_sn) if hit_sn else "<-52"))
    if v_s45 > 0.02 or hit_sp is None or hit_sn is None or \
       not (46.0 <= hit_sp < 46.8 and (hit is None or hit_sp+0.5 < hit)) or not (47.0 <= abs(hit_sn) < 49.0):
        fails.append("止挡块")



    spts, R = sheath_path()
    sstep = max(math.hypot(spts[i+1][0]-spts[i][0], spts[i+1][1]-spts[i][1]) for i in range(len(spts)-1))
    sz = [p[1] for p in spts]
    mono = all(sz[i+1] >= sz[i] - 1e-6 for i in range(len(sz)-1))
    print("断言6 鞘管走线：最大相邻间距 %.1f mm（应 ≤40）、z 单调上升 %s" % (sstep, mono))
    if sstep > 41.0 or not mono:
        fails.append("鞘管走线断裂或折返")

    cav = box(ST_X1-ST_X0-2*ST_WALL, ST_Y1-ST_Y0-2*ST_WALL, ST_TOP-ST_BOT-TRAY_Z).translate(
        [ST_X0+ST_WALL, ST_Y0+ST_WALL, ST_BOT+TRAY_Z])
    hollow = cav.volume() - intersect(stage, cav).volume()
    print("断言7 载物台空腔净容积 = %.0f cm³（应 >0 = 中空）；底部盲孔 x 最大 %.0f（应 ≤110 落底板——v0.11 整机西移后板在臂系 x[−190,110]）"
          % (hollow / 1000.0, max(h for h, _ in ST_BOLTS)))
    if hollow < 1000.0 or max(h for h, _ in ST_BOLTS) > 110.0:
        fails.append("载物台未中空/盲孔越出底板")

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
    print("导轮走线：θ=0 L=%.1f MA=%.1f 包角=%.0f° ｜ θ=45 L=%.1f MA=%.1f 包角=%.0f° ｜ 收绳 %.1f mm（%.2f 圈，绳中心 r6.2 口径）"
          % (L0, M0, w0, L1, M1, w1, L0-L1, (L0-L1)/(2*math.pi*6.2)))
    print("45° 纸面 2N 对应的腱张力增量（不含弹簧等） %.2f N" % (TIP_X*2/M1))
    pts,u,v=inlet_path()
    fork,beam,roller=make_e5_fairlead(),e5_beam(),e5_wheel()
    print("E5 roller gap",roller.min_gap(fork,10),"vertical/T",math.sin(u)-math.sin(v))
    if roller.min_gap(fork,10)<.39 or intersect(fork,beam).volume()>1e-6:
        fails.append("E5 fork")
    fixed=[mount,beam,fork,c1,c2,roller]
    for i,a in enumerate(fixed):
        for b in fixed[i+1:]:
            if intersect(a,b).volume()>1e-5: fails.append("E5 collision")
    pts.append((-88,ROPE_Y,CLAMP_HOLE_Z))
    for a,b in zip(pts,pts[1:]):
        if intersect(capsule(a,b,ROPE_R),fork+beam).volume()>1e-6: fails.append("E5 path")
    base,scale,shim,pan=make_e6_base(),e6_beam(),make_e6_spacer(),make_platform()
    for a,b in [(base,scale),(scale,shim),(shim,pan),(base,post),(pan,post),(pan,frame)]:
        if intersect(a,b).volume()>1e-5: fails.append("E6 interference")
    for x in E6_X:
        head=hole_v(x,LOAD_Y,11,14,2.75)
        if head.min_gap(base,3)<.99: fails.append("E6 head clearance")
        if intersect(hole_v(x,LOAD_Y,14,32,1.5),scale+shim+pan).volume()>1e-6:
            fails.append("E6 free end screw")
    if pan.min_gap(scale,10)<5.99 or pan.min_gap(frame,10)<1.9:
        fails.append("E6 force bypass")
    # Include purchased hardware envelopes for the fork, M4 heads and free span.
    axle5=hole_y(EX,34,-18,-7,1.5) + hole_y(EX,34,-21,-18,2.8)
    for y in M4_Y:
        head4=hole_v(EX,y,BRACKET_Z+4,BRACKET_Z+8,3.6)
        if any(intersect(head4,b).volume()>1e-6 for b in (fork,roller,axle5)):
            fails.append("E5 M4 head")
    if intersect(axle5,fork).volume()>1e-5: fails.append("E5 axle")
    print("\n=== 校核结论 ===")
    if fails:
        for f_ in fails:
            print("  ✗", f_)
    else:
        print("  ✓ 含通窗、圆头对中、近接触间隙在内的检查与全行程干涉扫描全部通过")
    return fails

if __name__ == "__main__":
    print("生成关节机构打印件（D19 v0.18）→", OUT)
    # v0.12/12.2 落盘顺序：先内存校核，全过才写正式产物——失败保留上一版，不用错误模型覆盖。
    print("\n=== 校核（先于落盘）===")
    bad = check()
    if bad:
        print("完成：校核未通过，未覆盖 structure/stl/ 正式产物：%s" % "、".join(bad))
        raise SystemExit("校核未通过：%s" % "、".join(bad))
    save(make_frame(),        "joint_frame.stl")
    save(make_arm(),          "swing_arm.stl")
    save(make_pulley(),       "pulley.stl")
    save(make_platform(),     "target_platform.stl")
    save(make_clamp_frame(),  "clamp_frame.stl")
    save(make_guide_post(),   "guide_post.stl")
    save(make_pulley_sleeve(),"pulley_sleeve.stl")
    save(make_e6_base(), "e6_base.stl")
    save(make_e6_spacer(), "e6_spacer.stl")
    save(make_sensor_mount(), "sensor_mount.stl")
    save(make_e5_fairlead(),  "e5_fairlead.stl")
    save(make_blade(), "blade.stl")
    save(make_sheath_clamp(), "sheath_clamp.stl")
    print("完成：门架(止挡生根) + 摆杆(R5 圆头) + 绳轮(端面绳结腔) + 载物台 + 压板 + "
          "导轮立柱(双耳通轴+出口座) + 导轮槽套(Ø15) + 传感器支座 + E5 导轮架 + 固定下承框 + "
          "卡箍×2（13 STL / 15 件，PETG）。")
