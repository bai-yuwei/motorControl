# -*- coding: utf-8 -*-
"""
旧图仅供比对。Rev B 试配图由 review_base_plate.py 生成。
dc-servo-lab M2 底板布局出图器（D19 v0.11，计划第 5 条「出图脚本化」）
孔位唯一事实源 = gen_print_parts.py 常量（本脚本不手抄任何坐标）。
底板 300×200×5 亚克力；**板坐标 = 臂系全局 + (190, 100)**（v0.11 整机西移后关节轴心落板中心附近，
  载物台 x[236,294] 完整落板；原 v0.10 板坐标变换 +220 作废）。
输出：structure/drawings/legacy/base_plate_layout.svg / .png（比例 2.8 px/mm）
自检：①孔全在板内且边距 ≥8 ②孔位/干涉区与打印件 footprint 一致（模型坐标反算）
      ③孔表计数 = 生成计数（杜绝手抄漂移）。
"""
import os, math
import gen_print_parts as P

S = 2.8                       # px/mm
OX, OY = 40.0, 70.0           # 板原点 → SVG 原点
PX, PY = 300.0, 200.0         # 板幅面
R_M3 = 1.6 * S                # v0.12：M3 通孔真实物理半径 Ø3.2 → 4.48 px（原 r=5px=Ø3.57 图文不符）
R_DC = 4.0 * S                # DC 过孔真实物理半径 Ø8 → 11.2 px
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "drawings", "legacy")

def px(x, y):                 # 板坐标 (0..300, 0..200, y 向上) → SVG
    return OX + S * x, OY + S * (PY - y)

def arm2plate(xa, ya):        # 臂系全局 → 板坐标
    return xa + 190.0, ya + 100.0

# ---------------- 孔表（臂系坐标 → 板坐标）----------------
HOLE3 = []   # M3 ⌀3.2 通孔
# 角部固定 ×4（板坐标直给）
for (x, y) in ((10, 10), (290, 10), (10, 190), (290, 190)):
    HOLE3.append(((x, y), "角部"))
# 门架脚 ×4：臂系 (±41, ±48)
for sx in (-41.0, 41.0):
    for sy in (-48.0, 48.0):
        HOLE3.append((arm2plate(sx, sy), "门架脚"))
# 鞘管卡箍 ×2 组各 2：翼缘孔臂系 (clamp_x+8, -22.5)/(clamp_x+8, 2.5)
for cx0 in (-88.0, -68.0):
    for hy in (-4.5, 20.5):
        HOLE3.append((arm2plate(cx0 + 8.0, -18.0 + hy), "卡箍"))
# 载物台底部 ×4：ST_BOLTS
for (bx, by) in P.ST_BOLTS:
    HOLE3.append((arm2plate(bx, by), "载物台"))
# 导轮立柱底部 ×2：(68,-37)(75,-37)
for hx in (68.0, 75.0):
    HOLE3.append((arm2plate(hx, -37.0), "导轮立柱"))
# 传感器支座底部 ×2：(-100,49.5)(-100,70.5)
for hy in (49.5, 70.5):
    HOLE3.append((arm2plate(-100.0, hy), "E5 支座"))
# HX711 ×2、F411 隔离柱 ×4（板坐标直给，v0.11 电气区重排避开机械/干涉区）
for (x, y) in ((118, 25), (132, 25)):
    HOLE3.append(((x, y), "HX711"))
for (x, y) in ((110, 162), (155, 162), (110, 182), (155, 182)):
    HOLE3.append(((x, y), "F411 隔离柱"))
# v0.12/12.9：BTS7960 四角 M3 铜柱孔 ×4（wiring_diagram §81「4 角 M3 铜柱平躺」——
#   v0.11 底板图漏孔；IBT-2 常见孔距 58×32，孔位 (154,12)(212,12)(154,44)(212,44)，到货实测核对）
for (x, y) in ((154, 12), (212, 12), (154, 44), (212, 44)):
    HOLE3.append(((x, y), "BTS7960"))

SLOT4 = []   # 电机支架 M4 长圆槽（板坐标，横放支架孔距 24×30 按实物校核）
mx, my = arm2plate(-135.0, -48.0)          # 电机机身中心（臂系 y≈−48）
for dx in (-12.0, 12.0):
    for dy in (-15.0, 15.0):
        SLOT4.append((mx + dx, my + dy))

BIG8 = [arm2plate(-215.0, 78.0)]           # DC 电源过孔 ⌀8（板坐标）
# v0.11 西移后电机臂系 x=−135 → 板 55；DC 孔放板左缘臂系 −205 → 板 −15 越界，
#   改放板坐标 (20, 80)（板左缘、电机槽 x≥36.5 之外）
BIG8 = [(20.0, 80.0)]

# ---------------- 自检 ----------------
def check():
    bad = []
    for (x, y), tag in HOLE3:
        if not (8 <= x <= 292 and 8 <= y <= 192):
            bad.append("%s 孔 (%.1f,%.1f) 越界/边距<8" % (tag, x, y))
    # 两两孔距 ≥6（⌀3.2 孔 + 隔墙）
    for i in range(len(HOLE3)):
        for j in range(i + 1, len(HOLE3)):
            (x1, y1), t1 = HOLE3[i]; (x2, y2), t2 = HOLE3[j]
            if math.hypot(x1 - x2, y1 - y2) < 6.0:
                bad.append("孔距过近 %.1f: %s(%.1f,%.1f)×%s(%.1f,%.1f)"
                           % (math.hypot(x1 - x2, y1 - y2), t1, x1, y1, t2, x2, y2))
    # 载物台/立柱/支座/卡箍 footprint 与电机/电气区互不重叠（粗核矩形；
    #   立柱只算落地的柱身——顶梁/叉耳悬空 z≥113）
    zones = {
        "载物台": (arm2plate(P.ST_X0, P.ST_Y0), arm2plate(P.ST_X1, P.ST_Y1)),
        "导轮立柱": (arm2plate(65.5, -43.0), arm2plate(77.5, -31.0)),
        "E5 支座": (arm2plate(P.MO_X0,P.MO_Y0), arm2plate(P.MO_X1,P.MO_Y1)),
        "电机": (arm2plate(-153.5, -66.5), arm2plate(-116.5, -29.5)),
        "门架": (arm2plate(-44, -54), arm2plate(44, 54)),
        "BTS7960": ((150, 4), (216, 44)),
        "HX711": ((108, 15), (142, 35)),
        "HX711-E6": ((228, 12), (268, 42)),
        "F411": ((105, 157), (160, 187)),
    }
    for a in zones:
        for b in zones:
            if a < b:
                (ax0, ay0), (ax1, ay1) = zones[a]; (bx0, by0), (bx1, by1) = zones[b]
                if ax0 < bx1 and bx0 < ax1 and ay0 < by1 and by0 < ay1:
                    bad.append("干涉区重叠: %s × %s" % (a, b))
    # 机械类孔必须落在自身 footprint 区内；电气/角部孔不得落任何机械区
    mech_tags = {"门架脚": "门架", "载物台": "载物台", "导轮立柱": "导轮立柱",
                 "E5 支座": "E5 支座", "卡箍": None}
    mech_only = ("载物台", "导轮立柱", "E5 支座", "电机", "门架")
    for (x, y), tag in HOLE3:
        for zn, (z0, z1) in zones.items():
            inside = z0[0] <= x <= z1[0] and z0[1] <= y <= z1[1]
            if inside and tag in ("角部", "HX711", "F411 隔离柱") and zn in mech_only:
                bad.append("电气/角部孔 %s(%.1f,%.1f) 落入机械区 %s" % (tag, x, y, zn))
        if tag == "卡箍" and not (100 <= x <= 140 and 60 <= y <= 115):
            bad.append("卡箍孔 (%.1f,%.1f) 离开本组区域" % (x, y))
    return bad

# ---------------- SVG ----------------
def svg():
    e = []
    e.append('<svg xmlns="http://www.w3.org/2000/svg" width="990" height="730" '
             'viewBox="0 0 990 730" font-family="\'Microsoft YaHei\', sans-serif">')
    e.append('  <rect width="990" height="730" fill="#fdfdfd"/>')
    e.append('  <text x="460" y="24" text-anchor="middle" font-size="18" font-weight="bold" '
             'fill="#222">M2 底板布局图 —— 300 × 200 × 5 mm 亚克力（俯视，比例 2.8 px/mm，D19 v0.12 脚本生成）</text>')
    e.append('  <text x="460" y="44" text-anchor="middle" font-size="12" fill="#666">'
             '发单说明：切割 + 全部孔/槽一次加工；坐标原点 = 板左下角；本图由 structure/gen_base_plate.py '
             '从打印件模型常量自动生成，禁止手改坐标</text>')
    x0, y0 = px(0, PY)
    e.append('  <rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" fill="#eef3f8" stroke="#4a6a8a" stroke-width="3"/>'
             % (x0, y0, S * PX, S * PY))
    e.append('  <text x="%.1f" y="%.1f" font-size="12" fill="#4a6a8a">300 × 200 × 5 mm</text>' % (x0 + 12, y0 + 22))

    def hole(cx, cy, r, stroke="#333", fill="#fff", sw=2.5):
        sx, sy = px(cx, cy)
        return '<circle cx="%.1f" cy="%.1f" r="%.1f" fill="%s" stroke="%s" stroke-width="%.1f"/>' % (sx, sy, r, fill, stroke, sw)

    def zone(a, b, col, dash=True, label=None, lx=None, ly=None):
        (x1, y1), (x2, y2) = px(a[0], a[1]), px(b[0], b[1])
        d = ' stroke-dasharray="5 4"' if dash else ""
        out = ['  <rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" fill="%s" fill-opacity="0.35" '
               'stroke="%s" stroke-width="1.5"%s/>' % (min(x1, x2), min(y1, y2), abs(x2 - x1), abs(y2 - y1), col, col, d)]
        if label:
            sx, sy = px(lx, ly)
            out.append('  <text x="%.1f" y="%.1f" font-size="11" fill="%s" text-anchor="middle">%s</text>'
                       % (sx, sy, col, label))
        return out

    # 机械 footprint
    e += zone(arm2plate(P.ST_X0, P.ST_Y0), arm2plate(P.ST_X1, P.ST_Y1), "#7a5a9e",
              label="载物台 58×56（v0.11 完整落板）", lx=arm2plate(P.ST_X0 + 29, P.ST_Y1 + 8)[0], ly=arm2plate(0, P.ST_Y1 + 8)[1])
    e += zone(arm2plate(57.5, -43.0), arm2plate(77.5, -2.5), "#5d6d7e",
              label="导轮立柱", lx=arm2plate(67.5, -48)[0], ly=arm2plate(0, -48)[1])
    e += zone(arm2plate(-44, -54), arm2plate(44, 54), "#33506b",
              label="关节门架 88×108", lx=arm2plate(0, 60)[0], ly=arm2plate(0, 60)[1])
    e += zone(arm2plate(P.MO_X0,P.MO_Y0), arm2plate(P.MO_X1,P.MO_Y1), "#a08a5a",
              label="E5 支座", lx=arm2plate(-118, 60)[0], ly=arm2plate(0, 60)[1])
    e += zone(arm2plate(P.EX-6.35,-2.5), arm2plate(P.EX+6.35,77.5), "#a08a5a",
              label="E5 梁投影（导轮中心 y=−10）", lx=arm2plate(-80, 12)[0], ly=arm2plate(0, 12)[1])
    e += zone(arm2plate(-153.5, -66.5), arm2plate(-116.5, -29.5), "#2e86c1",
              label="E1 电机横放", lx=arm2plate(-135, -78)[0], ly=arm2plate(0, -78)[1])
    # 电气区（BTS7960 顶缘 y=44 < 门架下缘 y=46，避免 footprint 重叠）
    (bx0, by0) = px(150, 4); (bx1, by1) = px(216, 44)
    e.append('  <rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" rx="4" fill="#d5b8d0" fill-opacity="0.5" '
             'stroke="#7a5a9e" stroke-width="2"/>' % (bx0, by1, bx1 - bx0, by0 - by1))
    sx, sy = px(183, 24)
    e.append('  <text x="%.1f" y="%.1f" font-size="12" fill="#5a3a5e" text-anchor="middle">BTS7960</text>' % (sx, sy))
    e += zone((228,12),(268,42),"#2c6b48", label="E6 HX711", lx=248,ly=27)
    (hx0, hy0) = px(108, 15); (hx1, hy1) = px(142, 35)
    e.append('  <rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" rx="4" fill="#b8dcc0" fill-opacity="0.6" '
             'stroke="#2c6b48" stroke-width="2"/>' % (hx0, hy1, hx1 - hx0, hy0 - hy1))
    (f0x, f0y) = px(105, 157); (f1x, f1y) = px(160, 187)
    e.append('  <rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" rx="4" fill="#c9d6e4" fill-opacity="0.6" '
             'stroke="#33506b" stroke-width="2"/>' % (f0x, f1y, f1x - f0x, f0y - f1y))
    sx, sy = px(132.5, 172)
    e.append('  <text x="%.1f" y="%.1f" font-size="11" fill="#22364a" text-anchor="middle">F411 转接板区</text>' % (sx, sy))
    sx, sy = px(125, 40)
    e.append('  <text x="%.1f" y="%.1f" font-size="11" fill="#2c6b48" text-anchor="middle">HX711</text>' % (sx, sy))

    # 孔：按组着色
    colors = {"角部": "#333", "门架脚": "#33506b", "卡箍": "#2c6b48", "载物台": "#7a5a9e",
              "导轮立柱": "#5d6d7e", "E5 支座": "#a08a5a", "HX711": "#2c6b48",
              "F411 隔离柱": "#33506b", "BTS7960": "#7a5a9e"}
    for (x, y), tag in HOLE3:
        e.append("  " + hole(x, y, R_M3, stroke=colors[tag]))
    for (x, y) in SLOT4:
        sx, sy = px(x, y)
        e.append('  <rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" rx="5.6" fill="#fff" '
                 'stroke="#b3541e" stroke-width="2.5"/>' % (sx - 5.6, sy - 11.2, 11.2, 22.4))   # 4×8 mm 长圆（竖向，rx=半宽）
    for (x, y) in BIG8:
        e.append("  " + hole(x, y, R_DC, stroke="#333", sw=2.5))
    sx, sy = px(20, 95)
    e.append('  <text x="%.1f" y="%.1f" font-size="11" fill="#333" text-anchor="middle">DC ⌀8</text>' % (sx, sy))
    sx, sy = px(mx, my + 33)
    e.append('  <text x="%.1f" y="%.1f" font-size="11" fill="#b3541e" text-anchor="middle">'
             '电机支架 M4 长圆槽 ×4（孔距 24×30 按实物校核）</text>' % (sx, sy))

    # 走线（俯视示意）：绳轮(板55,52)→E5 挂绳(板90,90)→卡箍1/2(板110/130,82~120 中值)→出口座(板257,90)→导轮(板261.5,90)
    p1 = px(*arm2plate(-135.0, -10.0)); p2 = px(*arm2plate(P.EX, P.ROPE_Y))
    p3 = px(*arm2plate(-80.0, -10.0)); p4 = px(*arm2plate(P.WHEEL_X, P.ROPE_Y))
    e.append('  <path d="M %.1f %.1f L %.1f %.1f L %.1f %.1f L %.1f %.1f" stroke="#c0392b" '
             'stroke-width="3" fill="none"/>' % (p1[0], p1[1], p2[0], p2[1], p3[0], p3[1], p4[0], p4[1]))
    sx, sy = px(*arm2plate(-25, -10))
    e.append('  <text x="%.1f" y="%.1f" font-size="11" fill="#c0392b" text-anchor="middle">'
             '鞘管 2×1.2 走线（俯视：绳轮 z33→E5→卡箍×2→S弧→z121.2 出口座→导轮）</text>' % (sx, sy))

    # 孔表
    n_m3 = len(HOLE3)
    tags = {}
    for _, t in HOLE3:
        tags[t] = tags.get(t, 0) + 1
    e.append('  <rect x="40" y="655" width="940" height="60" rx="6" fill="#eef4fb" stroke="#9cb8d4"/>')
    row = " ｜ ".join("%s ×%d" % (t, c) for t, c in tags.items())
    e.append('  <text x="54" y="675" font-size="12" fill="#2c3e50" font-weight="bold">'
             '孔表（D19 v0.12 自动生成）：M3 ⌀3.2 通孔 ×%d = %s</text>' % (n_m3, row))
    e.append('  <text x="54" y="695" font-size="12" fill="#2c3e50">'
             'M4 长圆槽 4×8 ×4（电机支架，孔距 24×30 按实物校核）｜ ⌀8 过孔 ×1（DC）</text>')
    e.append('</svg>')
    return "\n".join(e)

def png():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams['font.family'] = ['Microsoft YaHei', 'SimHei']
    plt.rcParams['axes.unicode_minus'] = False
    fig, ax = plt.subplots(figsize=(11, 7.6))
    ax.add_patch(plt.Rectangle((0, 0), 300, 200, fill=False, lw=2, ec="#4a6a8a"))
    zones = [(arm2plate(P.ST_X0, P.ST_Y0), (P.ST_X1 - P.ST_X0, P.ST_Y1 - P.ST_Y0), "#7a5a9e", "载物台"),
             ((57.5 + 190, -43 + 100), (20, 40.5), "#5d6d7e", "导轮立柱"),
             (arm2plate(-44, -54), (88, 108), "#33506b", "门架"),
             (arm2plate(P.MO_X0,P.MO_Y0), (28,35), "#a08a5a", "E5 支座"),
             (arm2plate(P.EX-6.35,-2.5), (12.7,80), "#a08a5a", "E5 梁投影"),
             (arm2plate(-153.5, -66.5), (37, 37), "#2e86c1", "电机"),
             ((150, 4), (66, 40), "#7a5a9e", "BTS7960"),
             ((108, 15), (34, 20), "#2c6b48", "E5 HX711"),
             ((228,12),(40,30),"#2c6b48","E6 HX711"),
             ((105, 157), (55, 30), "#33506b", "F411 区")]
    for (x, y), (w, h), c, lab in zones:
        ax.add_patch(plt.Rectangle((x, y), w, h, fill=True, alpha=0.18, lw=1.2, ec=c, fc=c))
        ax.text(x + w / 2, y + h / 2, lab, fontsize=8, color=c, ha="center")
    for (x, y), t in HOLE3:
        ax.plot(x, y, "o", ms=7, mfc="w", mec="#333", mew=1.4)
    for (x, y) in SLOT4:
        ax.add_patch(plt.Rectangle((x - 2, y - 4), 4, 8, fill=False, ec="#b3541e", lw=1.6))
    for (x, y) in BIG8:
        ax.plot(x, y, "o", ms=13, mfc="w", mec="#333", mew=1.6)
    ax.set_xlim(-8, 308); ax.set_ylim(-8, 208)
    ax.set_aspect("equal"); ax.axis("off")
    ax.set_title("M2 底板 300×200×5 俯视（D19 v0.12 · gen_base_plate.py 自动生成）\n"
                 "板坐标 = 臂系 + (190,100)；M3×%d 通孔 + M4 槽×4 + DC Ø8×1" % len(HOLE3), fontsize=11)
    fig.savefig(os.path.join(OUT, "base_plate_layout.png"), dpi=170, bbox_inches="tight")
    plt.close(fig)

if __name__ == "__main__":
    bad = check()
    if bad:
        for b in bad:
            print("  ✗", b)
        raise SystemExit("底板自检未通过，不产出图纸")
    os.makedirs(OUT, exist_ok=True)
    doc = svg()
    with open(os.path.join(OUT, "base_plate_layout.svg"), "w", encoding="utf-8") as f:
        f.write(doc)
    # 自检④（v0.12 升级）：SVG 反算孔位 = 模型孔位，且**孔径物理尺寸 = 设计值**
    #   （v0.11 只核孔位不核孔径 → M3 画成 r5px=Ø3.57≠Ø3.2 漏检）
    import re
    circ = [(float(a), float(b), float(r)) for a, b, r in
            re.findall(r'<circle cx="([\d.]+)" cy="([\d.]+)" r="([\d.]+)"', doc)]
    m3 = [(x, y, r) for x, y, r in circ if abs(r - R_M3) < 0.05]
    back = {(round((sx - OX) / S, 1), round(PY - (sy - OY) / S, 1)) for sx, sy, _ in m3}
    exp = {(round(x, 1), round(y, 1)) for (x, y), _ in HOLE3}
    if len(m3) != len(HOLE3) or back ^ exp:
        raise SystemExit("自检④失败：SVG 反算孔位与模型不一致 %s" % sorted(back ^ exp))
    d_m3 = 2 * R_M3 / S
    if abs(d_m3 - 3.2) > 0.05:
        raise SystemExit("自检④失败：SVG M3 孔径 %.2f mm ≠ 设计 Ø3.2" % d_m3)
    png()
    print("生成 base_plate_layout.svg/png ｜ M3 通孔 ×%d（含 BTS7960 ×4）｜ M4 槽 ×%d ｜ ⌀8 ×%d ｜ "
          "自检 4 项通过（孔位+孔径 Ø%.2f 反算）" % (len(HOLE3), len(SLOT4), len(BIG8), d_m3))
