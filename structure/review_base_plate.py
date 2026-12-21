"""M2 开孔复核。读装配网格、送印包和制板数据，另出核对图，不覆盖原设计。"""
import csv
from io import BytesIO
from itertools import combinations, product
import math
from pathlib import Path
import re
import xml.etree.ElementTree as ET
from zipfile import ZipFile

import numpy as np
import trimesh
import export_assembly as A
from matplotlib import pyplot as plt
from matplotlib.patches import Circle, Rectangle, FancyBboxPatch

ROOT = Path(__file__).resolve().parent
FAB = ROOT.parent / 'hardware/base_board/fabrication'
OUT = ROOT / 'drawings'
OFFSET = np.array(A.PLATE_ORIGIN)
PCB = (33, 112, 100, 80)  # 俯视，元件面朝上，原图旋转 180°
HEIGHT = 40
DIAM = A.CLEAR_D  # 亚克力建议成品孔径，PCB 保持 Ø3.2
# E1 输出轴朝 +Y。支架外立面 Y=81，底脚从 Y=41 起，第一排距自由端 8。
BRACKET = (A.MOTOR_X+OFFSET[0]-20, 41, 40, 40)
SLOTS = [('E1 支架', BRACKET[0]+x, BRACKET[1]+y) for x in (5, 35) for y in (8, 32)]
SLOT_W, SLOT_L = 3.6, 10
# 91766.pdf 第 3 页的四角孔矢量中心约 39.95 × 39.98，并无孔距标注。
DRIVER = [('E2 驱动板', x, y) for x in (92, 132) for y in (15, 55)]
E2_D = 4
NAMES = {'joint_frame': '门架', 'e6_base': 'E6 固定座', 'guide_post': '导轮立柱',
         'sheath_clamp': '卡箍', 'sensor_mount': 'E5 支座'}


def mechanical():
    """比对送印方向变换前后的三角面，用离底 0.25 mm 处的闭合轮廓找孔。"""
    holes, zones = [], []
    parts = A.PARTS + [('e6_base.stl', None, (0, 0, 0), '')]
    with ZipFile(ROOT / 'FDM_v018.zip') as z:
        for filename, rotation, pos, _ in parts:
            name = Path(filename).stem
            if name not in NAMES:
                continue
            assert rotation is None and pos[2] == 0
            mesh = trimesh.load_mesh(ROOT / 'stl' / filename)
            qty = 2 if name == 'sheath_clamp' else 1
            entry, = [f for f in z.namelist() if f.endswith(f'/{name}_x{qty}.stl')]
            packed = trimesh.load_mesh(BytesIO(z.read(entry)), file_type='stl')
            tri = mesh.triangles
            if name == 'guide_post':
                tri = tri[..., [2, 1, 0]] * [1, 1, -1]
            np.testing.assert_allclose(tri - tri.min(axis=(0, 1)), packed.triangles,
                                       rtol=0, atol=1e-5)
            section = mesh.section((0, 0, 1), (0, 0, .25))
            contours = []
            for e in section.entities:
                assert e.closed
                xy = e.discrete(section.vertices)[:, :2] + OFFSET + pos[:2]
                contours.append((xy.min(0), np.ptp(xy, axis=0)))
            lo, size = max(contours, key=lambda pair: np.prod(pair[1]))
            zones.append((NAMES[name], *lo, *size))
            # 排除 E5 的 M5 沉孔与 E6 的矩形槽。Ø4.2 为嵌件预孔。
            d = 3.4 if name == 'joint_frame' else 4.2
            for lo, size in contours:
                if np.allclose(size, d, atol=.001):
                    holes.append((NAMES[name], *np.round(lo + size / 2, 3)))
    assert len(holes) == 16
    return holes, zones


def pcb_holes():
    """KiCad 左上原点、Y 向下。制板钻孔文件的 Y 已经取反。"""
    source = (FAB.parent / 'base_board.kicad_pcb').read_text(encoding='utf8')
    assert re.search(r'\(gr_rect\s+\(start 0 0\)\s+\(end 100 80\)', source)
    holes = {}
    for fp in source.split('(footprint "MountingHole:')[1:]:
        block = fp.split('(embedded_fonts')[0]
        ref = re.search(r'\(property "Reference" "(H\d+)"', block)[1]
        x, y = map(float, re.search(r'\(at ([\d.]+) ([\d.]+)\)', block).groups())
        assert re.search(r'np_thru_hole circle\s+\(at 0 0\)\s+\(size 3\.2 3\.2\)\s+\(drill 3\.2\)', block)
        holes[ref] = x, y
    cam = (FAB / 'D22_RevB_CAM.zip').read_bytes()
    order = FAB / 'D22_RevB_Order.zip'
    if order.exists():
        with ZipFile(order) as z:
            assert z.read('D22_RevB_CAM.zip') == cam
    with ZipFile(BytesIO(cam)) as z:
        drill = z.read('base_board-NPTH.drl').decode()
        edge = z.read('base_board-Edge_Cuts.gm1').decode()
    assert '%MOMM*%' in edge and '%FSLAX46Y46*%' in edge
    assert re.findall(r'X(-?\d+)Y(-?\d+)D0[12]', edge) == [
        ('0', '0'), ('100000000', '0'), ('100000000', '-80000000'),
        ('0', '-80000000'), ('0', '0')]
    assert 'METRIC' in drill and re.findall(r'T\d+C([\d.]+)', drill) == ['3.200']
    points = [(float(x), -float(y)) for x, y in re.findall(r'X([-\d.]+)Y([-\d.]+)', drill)]
    assert sorted(holes.values()) == sorted(points) == [(3, 3), (3, 77), (97, 3), (97, 77)]
    x0, y0, w, h = PCB
    return [('PCB ' + ref, x0+w-x, y0+y) for ref, (x, y) in sorted(holes.items())]


def check(holes, posts):
    # 旧图的比例仅用于还原旧孔心。不能把带标注的 SVG 直接当作刀路。
    root = ET.parse(OUT / 'base_plate_layout.svg')
    old = {(round((float(e.get('cx'))-40)/2.8, 2), round((630-float(e.get('cy')))/2.8, 2))
           for e in root.findall('.//{*}circle') if e.get('r') == '4.5'}
    assert len(old) == 30 and {(x, y) for _, x, y in holes} <= old
    print('旧图需替换的电气孔', sorted(old - {(x, y) for _, x, y in holes}))
    # 圆与 Y 向长圆统一表示成中心线半长 t、半径 r 的胶囊。
    cuts = [(x, y, 0, DIAM/2) for _, x, y in holes+posts]
    cuts += [(x, y, 0, E2_D/2) for _, x, y in DRIVER]
    cuts += [(x, y, (SLOT_L-SLOT_W)/2, SLOT_W/2) for _, x, y in SLOTS]
    edge = min(min(x, 300-x, y-t, 200-y-t)-r for x, y, t, r in cuts)
    web = min(math.hypot(x-u, max(0, abs(y-v)-t-s))-r-q
              for (x, y, t, r), (u, v, s, q) in combinations(cuts, 2))
    print(f'孔边到板边最小 {edge:g} mm，孔间净距最小 {web:g} mm')
    assert edge >= 8 and web >= 3.5

    # 对装配三角面逐面取包围盒。覆盖 PCB 的下面留 3 mm 焊脚包络。
    x0, y0, w, h = PCB
    top = 0
    gap = float('inf')
    groups = A.build_groups()
    assert '底板' in groups[0][0]
    # 只有四个橡胶底面可以落桌。检查预览未建模的底部紧固件尺寸链。
    supports = []
    for name, tri, _ in groups:
        bottom = tri[..., 2].min()
        if name == 'M11 橡胶机脚':
            assert np.isclose(bottom, A.TABLE_Z)
            xy = tri[..., :2]
            supports.append(tuple((xy.min((0, 1))+xy.max((0, 1)))/2+OFFSET))
        else:
            assert bottom > A.TABLE_Z, name
    assert sorted(supports) == sorted(A.FEET_XY)
    # 门架和支架上穿下锁，板下平垫+螺母厚 0.5+2.4；其余按头高 3+垫片。
    protrusion = max(16-A.P.FOOT_T-A.PLATE_T, 12-1.5-A.PLATE_T,
                     A.WASHER_T+2.4, A.WASHER_T+3)
    print(f'M11 四脚共面 z={A.TABLE_Z:g}，紧固件名义最小离桌距离 {A.FOOT_H-protrusion:g} mm')
    assert A.FOOT_H > protrusion
    # E2 模块方向可旋转 180°，按距孔中心向外各 7 mm 的包络检查。
    drive_gap = float('inf')
    for name, triangles, _ in groups[1:]:
        tri = triangles + [*OFFSET, 0]
        lo, hi = tri.min(axis=1), tri.max(axis=1)
        dx = np.maximum(0, np.maximum(lo[:, 0]-139, 85-hi[:, 0]))
        dy = np.maximum(0, np.maximum(lo[:, 1]-62, 8-hi[:, 1]))
        drive_gap = min(drive_gap, np.hypot(dx, dy).min())
        over = (lo[:, 0] <= x0+w) & (hi[:, 0] >= x0) & (lo[:, 1] <= y0+h) & (hi[:, 1] >= y0)
        if over.any():
            top = max(top, hi[over, 2].max())
            print('PCB 投影内', name, round(hi[over, 2].max(), 3))
        active = (hi[:, 2] >= 0) & (lo[:, 2] <= HEIGHT)
        if active.any():
            for _, x, y in posts:
                delta = np.maximum(np.maximum(lo[active, :2] - [x, y], [x, y] - hi[active, :2]), 0)
                gap = min(gap, np.linalg.norm(delta, axis=1).min() - 3)
    print(f'焊脚净空 {HEIGHT-3-top:g} mm，Ø6 隔离柱径向净空下界 {gap:g} mm')
    print(f'E2 54×54 包络距原装配投影下界 {drive_gap:g} mm')
    assert drive_gap >= 5
    assert HEIGHT-3-top > 5 and gap >= 4.99


def draw(holes, zones, posts):
    ink, grey, teal, blue, amber = '#132e43', '#496578', '#006e63', '#175bb2', '#a24b0b'
    plt.rcParams.update({'font.family': ['Microsoft YaHei', 'DejaVu Sans'],
                         'svg.hashsalt': 'M2', 'svg.fonttype': 'none'})
    fig = plt.figure(figsize=(420/25.4, 297/25.4))
    ax = fig.add_axes([0, 0, 1, 1], xlim=(-24, 396), ylim=(-48, 249))
    ax.set_axis_off()

    def label(x, y, s, c=ink, size=10, align='center', bold=False):
        ax.text(x, y, s, fontsize=size, color=c, va='center', ha=align,
                weight='bold' if bold else 'normal', linespacing=1.5)

    def box(x, y, w, h, edge, fill, style='-', lw=1):
        ax.add_patch(Rectangle((x, y), w, h, ec=edge, fc=fill, lw=lw, ls=style))

    label(-8, 231, 'M2    亚克力底板开孔复核', ink, 22, 'left', True)
    label(-8, 217, '300 × 200 × 5 mm    /    俯视，左下角为原点    /    臂系坐标加 (190, 100)', grey, 12, 'left')
    label(382, 231, '试配版   /   切割前核对 E1、E2', amber, 16, 'right', True)
    label(382, 217, '结构  v0.18     /     主板  D22 Rev B     /     A3  1∶1', grey, 12, 'right')
    box(0, 0, 300, 200, ink, '#fbfdff', lw=1.4)
    for x in range(0, 301, 25):
        ax.plot([x, x], [0, -2], color=grey, lw=.7)
        label(x, -6, str(x), grey, 9)
    for y in range(0, 201, 25):
        ax.plot([-2, 0], [y, y], color=grey, lw=.7)
        label(-7, y, str(y), grey, 9)
    box(*PCB, blue, '#e9f2ff', '--', 1.4)
    label(52, 159, f'D22  Rev B\n100 × 80\n柱高 {HEIGHT}', blue, 11, bold=True)
    label(43, 172, '← DC', blue, 10, bold=True)
    label(95.4, 119, 'USB ↓', blue, 9, bold=True)
    label(83, 186, '↑  J2 – J5', blue, 10)
    box(75.65, 97.5, 12.7, 80, grey, '#e1e9ed', ':')
    box(75, 82, 14, 40.5, grey, '#e1e9ed', ':')
    label(82, 103, 'E5', grey, 10)
    for name, x, y, w, h in zones:
        box(x, y, w, h, teal, '#def2ed')
        if name == '导轮立柱':
            label(x+w/2, y-5, name, teal)
        elif name == 'E5 支座':
            label(x+w/2, y+h/2, name, teal, 10)
        else:
            label(x+w/2, y+h/2, name, teal, 10 if name == '卡箍' else 13, bold=True)
    for x, y, w, h, title in [(*BRACKET, 'E1  支架 ↑\n30 × 24'),
                              (85, 8, 54, 54, 'E2  驱动板\n约 40 × 40\n功率端 ↓')]:
        box(x, y, w, h, amber, '#fff2df', '--')
        label(x+w/2, y+h/2, title, amber, 11, bold=True)
    for x, y, title in [(145, 163, 'E5'), (231, 12, 'E6')]:
        box(x, y, 40, 30, grey, '#eff4f7', ':')
        label(x+20, y+15, f'{title}  HX711\n绝缘胶座', grey, 10)
    for _, x, y in SLOTS:
        ax.add_patch(FancyBboxPatch((x-SLOT_W/2, y-SLOT_L/2), SLOT_W, SLOT_L,
                     boxstyle=f'round,pad=0,rounding_size={SLOT_W/2}', ec=amber, fc='white'))
        ax.plot(x, y, '+', color=amber, markersize=5, mew=.7)
    for x, y in A.FEET_XY:
        ax.add_patch(Circle((x, y), A.FOOT_D/2, ec=grey, fc='#e6edf1', ls='--', lw=.8))
    for name, x, y in holes + posts + DRIVER:
        col = blue if name.startswith('PCB') else ink if name == '角部' else teal
        if name == 'E2 驱动板':
            col = amber
        ax.add_patch(Circle((x, y), (E2_D if col == amber else DIAM)/2, ec=col, fc='white', lw=1.1))
        ax.plot(x, y, '+', color=col, markersize=5, mew=.7)
        if name.startswith('PCB'):
            label(x+(-6 if x > 80 else 6), y, name[-2:], col, 9)
    box(309, 0, 75, 200, 'none', '#f1f6fa')
    label(315, 189, '孔组   /   中心坐标 mm', ink, 13, 'left', True)
    for i, name in enumerate(['门架', '卡箍', 'E6 固定座', '导轮立柱', 'E5 支座', '角部', '主板提案', 'E1 支架', 'E2 驱动板']):
        pts = [(x, y) for tag, x, y in holes+SLOTS+DRIVER if tag == name]
        color = ink if name == '角部' else teal
        if name in ('E1 支架', 'E2 驱动板'):
            color = amber
        if name == '主板提案':
            pts = [(x, y) for _, x, y in posts]
            color = blue
        axes = [sorted(set(axis)) for axis in zip(*pts)]
        assert pts and list(product(*axes)) == sorted(pts)
        coords = '  ×  '.join(', '.join(f'{v:g}' for v in axis) for axis in axes)
        title = 'M11 机脚' if name == '角部' else name
        label(315, 174-i*19, f'{title}    ×{len(pts)}', color, 11, 'left', True)
        label(315, 167-i*19, coords, ink, 11, 'left')
    label(315, 6, 'X 列表 × Y 列表，取全部组合', grey, 9, 'left')
    label(-7, -19, f'亚克力通孔   /   机械、角部和主板 Ø{DIAM} × 24     ·     E2 Ø{E2_D} × 4     ·     E1 纵槽 {SLOT_W} × {SLOT_L} × 4', ink, 12, 'left', True)
    label(-7, -31, 'E1 输出轴朝 +Y，按槽调绳轮。E2 孔距由矢量图推算。先装 E5，再装主板。标注图不作刀路。', grey, 11, 'left')
    label(-7, -40, f'四角虚线圆为板下 M11 机脚 Ø{A.FOOT_D:g} × {A.FOOT_H:g} 投影，仅切中心 Ø{DIAM:g} 孔。', ink, 11, 'left')
    ax.plot([278, 278, 378, 378], [-29, -32, -32, -29], color=ink, lw=1)
    label(328, -25, '100 mm   /   原尺寸打印校验', ink, 10)
    fig.savefig(OUT / 'base_plate_review.png', dpi=105)
    fig.savefig(OUT / 'base_plate_review.svg', metadata={'Date': None})
    plt.close(fig)


def templates(holes, posts):
    """同一组毫米轮廓生成无标注试制图和左侧 A4 纸样。"""
    def contours(xmax):
        paths = []
        for name, x, y in holes + posts + DRIVER:
            if x < xmax:
                r = (E2_D if name == 'E2 驱动板' else DIAM)/2
                paths.append(f'<circle cx="{x:g}" cy="{200-y:g}" r="{r:g}"/>')
        for _, x, y in SLOTS:
            r = SLOT_W/2
            b = 200-y + SLOT_L/2-r
            a = 200-y - SLOT_L/2+r
            paths.append(f'<path d="M{x-r:g} {a:g} A{r:g} {r:g} 0 0 1 {x+r:g} {a:g} '
                         f'V{b:g} A{r:g} {r:g} 0 0 1 {x-r:g} {b:g} Z"/>')
        return '\n'.join(paths)

    svg = '<svg xmlns="http://www.w3.org/2000/svg"'
    trial = f'''{svg} width="300mm" height="200mm" viewBox="0 0 300 200">
<title>M2 试制轮廓，核实 E1/E2 后使用，单位 mm，按线中心加工</title>
<g fill="none" stroke="black" stroke-width="0.05">
{contours(300)}
<rect width="300" height="200"/>
</g></svg>'''
    (OUT / 'base_plate_trial_mm.svg').write_text(trial, encoding='utf8')
    feet = ''.join(f'<circle cx="{x}" cy="{200-y}" r="{A.FOOT_D/2:g}"/>' for x,y in A.FEET_XY if x < 160)
    a4 = f'''{svg} width="210mm" height="297mm" viewBox="0 0 210 297">
<g font-family="Microsoft YaHei,sans-serif" fill="#132e43" font-size="4">
<text x="20" y="18" font-size="6" font-weight="bold">M2  /  左侧装配试样     1∶1</text>
<text x="20" y="28">仅打印左侧 160 mm。A4 纵向、实际大小、无缩放，先验证下方标尺。</text>
<g transform="translate(25 38)">
<g fill="none" stroke="#8499a7" stroke-width="0.22" stroke-dasharray="2 1">
<path d="M160 0H0V200H160"/>
{feet}
<rect x="33" y="8" width="100" height="80"/>
<rect x="{BRACKET[0]:g}" y="{200-BRACKET[1]-40:g}" width="40" height="40"/>
<rect x="85" y="138" width="54" height="54"/>
<path d="M25 110H100 M55 107V113"/>
</g>
<g fill="none" stroke="black" stroke-width="0.22">
{contours(160)}
</g>
<g text-anchor="middle">
<text x="65" y="42">Rev B · 94 × 74</text>
<text x="45" y="24">← DC</text>
<text x="95" y="85">USB ↓</text>
<text x="113" y="109">绳中心 Y=90</text>
<text x="55" y="137">E1 轴朝 ↑</text>
<text x="55" y="144">30 × 24</text>
<text x="112" y="164">E2 约 40 × 40</text>
<text x="112" y="171">功率端 ↓</text>
</g></g>
<text x="25" y="247">左下角 (0, 0)    /    虚线圆是 M11 机脚投影，只加工中心孔。E2 虚框含余量。</text>
<path d="M25 259V264H125V259 M16 138H11V238H16" stroke="#132e43" stroke-width="0.3" fill="none"/>
<text x="75" y="260" text-anchor="middle">100 mm</text>
<text x="0" y="0" transform="translate(17 188) rotate(-90)" text-anchor="middle">100 mm</text>
<text x="25" y="277">确认 E1 螺钉入槽、绳轮对线，E2 四孔同心且隔离柱不碰散热片。</text>
</g></svg>'''
    (OUT / 'base_plate_fit_A4.svg').write_text(a4, encoding='utf8')


if __name__ == '__main__':
    holes, zones = mechanical()
    holes += [('角部', x, y) for x, y in A.FEET_XY]
    posts = pcb_holes()
    check(holes, posts)
    draw(holes, zones, posts)
    templates(holes, posts)
    with (OUT / 'base_plate_review.csv').open('w', encoding='utf-8-sig', newline='') as f:
        rows = csv.writer(f)
        rows.writerow(['试配版孔组', 'X_mm', 'Y_mm', '孔径或槽宽_mm', 'Y向总长_mm', '依据'])
        for name, x, y in sorted(holes) + posts:
            status = 'M11 机脚沿用角孔' if name == '角部' else 'v0.18 STL 孔心'
            rows.writerow([name, x, y, DIAM, DIAM, 'Rev B 安装提案' if name.startswith('PCB') else status])
        for name, x, y in DRIVER:
            rows.writerow([name, x, y, E2_D, E2_D, '矢量图推算，试配确认'])
        for name, x, y in SLOTS:
            rows.writerow([name, x, y, SLOT_W, SLOT_L, '长圆槽中心，M3，核对绳平面'])
