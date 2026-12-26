"""M2 开孔复核。读装配网格、送印包和制板数据，另出核对图，不覆盖原设计。"""
import csv
from io import BytesIO
from itertools import combinations, product
import math
from pathlib import Path
import re
import sys
import xml.etree.ElementTree as ET
from zipfile import ZipFile

import numpy as np
import trimesh
import board_mounts as B
from board_mounts import PCB, BRACKET, SLOTS, SLOT_W, SLOT_L
import export_assembly as A
from matplotlib import pyplot as plt
from matplotlib.patches import Circle, Rectangle, FancyBboxPatch

if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')

ROOT = Path(__file__).resolve().parent
FAB = ROOT.parent / 'hardware/base_board/fabrication'
OUT = ROOT / 'drawings'
OFFSET = np.array(A.PLATE_ORIGIN)
HEIGHT = B.MAIN.height
DIAM = A.CLEAR_D
DRIVER = [('E2 驱动板', x, y) for x,y in B.DRIVE.holes]
E2_D = B.DRIVE.plate_d


def mechanical():
    return B.mechanical(A.PARTS, verify_pack=True)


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


def check_boards(groups, holes):
    """板件内部用实体交集。外部按逐三角面包围盒保守筛查，允许贴合。"""
    parts = {tag: solid for tag, solid, _ in B.electronics()}
    plate = B.cut_plate(holes, A.FEET_XY)
    for spec in (B.MAIN, B.DRIVE):
        upper, lower = spec.engagement()
        assert min(upper, lower) >= 3 and spec.thread-max(upper, lower) >= 1
        assert spec.washer_d/2 > spec.plate_d-1.5  # 螺杆偏至孔边仍盖住孔口
        print(f'{spec.name} 上下旋入 {upper:g}/{lower:g}，距牙底 {spec.thread-upper:g}/{spec.thread-lower:g} mm')
    sink = np.array(parts['M13 散热片假设'].bounding_box()).reshape(2,3)
    side = np.maximum(np.maximum(sink[0,:2]-B.DRIVE.holes, B.DRIVE.holes-sink[1,:2]), 0)
    side_gap = np.linalg.norm(side, axis=1).min()-B.POST_D/2
    assert sink[0,2] >= 5 and side_gap > 0
    print(f'E2 假设散热片底距 {sink[0,2]:g}，柱边距 {side_gap:g} mm')

    # 插头的直线插拔空间与上方起子通道，仅用于检查，不计入装配体。
    def access(tag, axis, distance, margin):
        lo, hi = np.array(parts[tag].bounding_box()).reshape(2,3)
        length = hi-lo + 2*np.array(margin)
        start = lo-margin
        start[axis] = hi[axis] if distance > 0 else lo[axis]+distance
        length[axis] = abs(distance)
        parts[tag+' 插拔'] = B.block(*start, *length)

    access('M12 USB', 1, -35, (2,0,2))
    access('M12 DC', 0, -35, (0,2,1))
    for i in range(2,6):
        access(f'M12 J{i}', 1, 25, (0,0,0))
    access('M13 功率端', 1, -25, (0,0,0))
    for spec in (B.MAIN, B.DRIVE):
        for i, (x,y) in enumerate(spec.holes, 1):
            tag = f'{spec.name} H{i} 上螺丝'
            parts[tag+' 工具'] = B.P.hole_v(x,y,parts[tag].bounding_box()[-1],85,3)
    limits = np.array([s.bounding_box() for s in parts.values()]).reshape(-1,2,3)
    print(f'板件紧固件最低离桌 {limits[:,0,2].min()-A.TABLE_Z:g} mm')
    assert limits[:,0,2].min() > A.TABLE_Z
    def no_overlap(solids):
        bounds = [(name,s,*np.array(s.bounding_box()).reshape(2,3)) for name,s in solids]
        for (a,sa,lo,hi), (b,sb,start,end) in combinations(bounds,2):
            if (np.minimum(hi,end)-np.maximum(lo,start) > 1e-6).all():
                collision = B.P.intersect(sa,sb)
                assert collision.status() == B.P.M.Error.NoError and abs(collision.volume()) < 1e-5, (a,b,collision.volume())

    no_overlap([('M2',plate), *parts.items()])
    # M8、M11 与底板和上层落脚件。用导出的打印网格复核盲孔深度和螺钉头。
    mounts = [('M2',plate), *((tag,s) for tag,s,_ in B.base_fasteners(holes))]
    for name,tri,_ in groups[1:]:
        if name.startswith('M8 ') or (tri[...,2].min()>0 and not name.startswith(('E1 ','绳轮 ','M11 '))):
            continue
        vertices = tri.reshape(-1,3)+[*OFFSET,0]
        m = trimesh.Trimesh(vertices, np.arange(len(vertices)).reshape(-1,3))
        assert m.is_volume, name
        s = B.P.M.Manifold(B.P.M.Mesh(m.vertices.astype('float32'),m.faces.astype('uint32')))
        assert s.status() == B.P.M.Error.NoError, name
        mounts.append((name,s))
    no_overlap(mounts)
    print('底板、机脚、机械紧固件、支撑面及电机绳轮装配通过')

    def outside(name, triangles):
        lo = triangles.min(axis=1) + [*OFFSET,0]
        hi = triangles.max(axis=1) + [*OFFSET,0]
        possible = ((limits[:,1] > lo.min(0)) & (limits[:,0] < hi.max(0))).all(axis=1)
        for i in np.flatnonzero(possible):
            low, high = limits[i]
            assert not ((lo < high-1e-5) & (hi > low+1e-5)).all(axis=1).any(), (name,list(parts)[i])

    for name, tri, _ in groups[1:]:
        outside(name, tri)
    for angle in np.arange(-45,45.1,.5):
        outside(f'摆杆 {angle:g}°', A.arm_tris(angle))
    print('M12–M14、插拔和工具空间检查通过，摆杆 −45° 至 +45° 每 0.5° 取样')


def check(holes, posts):
    # 旧图的比例仅用于还原旧孔心。不能把带标注的 SVG 直接当作刀路。
    root = ET.parse(OUT / 'legacy' / 'base_plate_layout.svg')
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
    assert tuple((x,y) for _,x,y in posts) == B.MAIN.holes
    groups = A.build_groups(include_boards=False)
    assert '底板' in groups[0][0]
    # 只有四个橡胶底面可以落桌。将模型最低点与紧固件尺寸链对照。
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
    assert np.isclose(min(t[...,2].min() for name,t,_ in groups if name.startswith('M8 ')),
                      -A.PLATE_T-protrusion)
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
    print(f'焊脚净空 {HEIGHT-3-top:g} mm，直径6 隔离柱径向净空下界 {gap:g} mm')
    print(f'E2 54×54 包络距原装配投影下界 {drive_gap:g} mm')
    assert drive_gap >= 5
    assert HEIGHT-3-top > 5 and gap >= 4.99
    check_boards(groups, [(name,x,y) for name,x,y in holes if name != '角部'])
    return top


def sections(top):
    """按 Z 尺寸绘制两组固定件，右侧为同高度的邻件投影。"""
    ink, steel, blue, teal, amber = '#17334c', '#58758c', '#c7deeb', '#087964', '#ae5614'
    fig, axes = plt.subplots(1,2,figsize=(12,7))
    fig.subplots_adjust(left=.03,right=.97,top=.88,bottom=.10,wspace=.06)
    fig.suptitle('M2    /    电路板固定剖面      ·      每板 4 套      ·      单位 mm',color=ink,fontsize=17)
    for ax,spec in zip(axes,(B.MAIN,B.DRIVE)):
        main = spec == B.MAIN
        title = 'M12   D22 Rev B   /   先装 E5' if main else 'M13   IBT-2   /   待实测'
        ax.set(xlim=(-13,57),ylim=(-18,54))
        ax.axis('off')
        ax.set_title(title,fontsize=14,color=teal if main else amber,weight='bold')
        def rect(x,y,w,h,color):
            ax.add_patch(Rectangle((x,y),w,h,fc=color,ec=ink,lw=.65))
        def label(x,y,s,c=ink):
            ax.text(x,y,s,fontsize=10.5,color=c,va='center',linespacing=1.5)
        def dim(x,a,b,s,c):
            ax.annotate('',(x,a),(x,b),arrowprops=dict(arrowstyle='<->',color=c,shrinkA=0,shrinkB=0))
            label(x+1,(a+b)/2,s,c)
        h,t,w = spec.height,B.PCB_T,B.WASHER_T
        z = -A.PLATE_T
        u,l = spec.engagement()
        rect(-5,z,61,-z,blue)
        rect(-3,0,6,h,'#edf3f6')
        rect(-3,h,45,t,teal)
        rect(-3,h+t,6,w,'#f4c455')
        rect(-spec.washer_d/2,z-w,spec.washer_d,w,steel)
        for y in (0,h-spec.thread):
            rect(-1.5,y,3,spec.thread,'white')
        rect(-1.5,h-u,3,spec.top,steel)
        rect(-2.75,h+t+w,5.5,3,steel)
        rect(-1.5,z-w,3,spec.bottom,steel)
        rect(-2.75,z-w-3,5.5,3,steel)
        dim(-12,0,h,f'{h:g}',teal)
        label(5,h+7.8,f'上  M3×{spec.top}  +  Ø6 尼龙垫    /    旋入 {u:g}')
        label(5,h+4.1,f'板厚 {t:g}    ·    孔 Ø3.2'+('' if main else '（假设）'))
        label(5,-2.5,f'亚克力 5    ·    孔 Ø{spec.plate_d:g}')
        label(5,-8,f'下  M3×{spec.bottom}  +  Ø{spec.washer_d} 平垫    /    旋入 {l:g}')
        label(5,-12,'螺钉头离桌 6.5',teal)
        ax.plot([-11,56],[A.TABLE_Z]*2,color=ink,lw=1.2)
        label(44,-12,'桌面')
        if main:
            label(5,15,'PA66 圆柱\nM3 双内牙\n单端牙深 ≥8')
            rect(25,h-3,1,3,steel)
            rect(22,top-4,7,4,amber)
            ax.plot([22,34],[top,top],ls=':',color=amber)
            ax.plot([25,34],[h-3,h-3],ls=':',color=amber)
            dim(33,top,h-3,f'净空 {h-3-top:.1f}',amber)
            label(23,20,f'E5 最高 {top:g}\n焊脚下伸按 3 计',amber)
        else:
            label(-5,42,'短柱高度 ≥ 散热片下伸量 + 5\n侧面避开柱身，另核通风和温升。',amber)
            label(-5,31,'示意采用 15 高 PA66 双内牙柱，单端牙深 ≥6。')
            rect(22,h-B.SINK_DROP,20,B.SINK_DROP,steel)
            label(24,10,'散热片 10','white')
            dim(32,0,h-B.SINK_DROP,'底距 5',amber)
    fig.text(.5,.045,'两侧平垫均厚 0.5    /    柱外径 ≤6    /    对角轻锁，确认螺丝没有顶底    /    邻件为高度示意，横向位置不按比例',
             ha='center',color=ink,fontsize=11)
    fig.savefig(OUT/'assembly_board_mount.png',dpi=145)
    plt.close(fig)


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
    label(52, 159, f'D22  Rev B\n100 × 80\nPA66 柱高 {HEIGHT}', blue, 11, bold=True)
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
    for x, y, title in B.HX:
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
    for i, name in enumerate(['门架', '卡箍', 'E6 固定座', '导轮立柱', 'E5 支座', '角部', 'M12 主板', 'E1 支架', 'E2 驱动板']):
        pts = [(x, y) for tag, x, y in holes+SLOTS+DRIVER if tag == name]
        color = ink if name == '角部' else teal
        if name in ('E1 支架', 'E2 驱动板'):
            color = amber
        if name == 'M12 主板':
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
    (OUT / 'base_plate_a4_template.svg').write_text(a4, encoding='utf8')


def write_dxf(holes: list[tuple[str, float, float]],
              posts: list[tuple[str, float, float]]) -> None:
    """输出供激光切割店导入的毫米制 ASCII DXF 轮廓。"""
    lines = [
        '0', 'SECTION', '2', 'HEADER',
        '9', '$ACADVER', '1', 'AC1009',
        '9', '$INSUNITS', '70', '4',
        '0', 'ENDSEC',
        '0', 'SECTION', '2', 'ENTITIES',
    ]

    def circle(x, y, radius, layer):
        lines.extend([
            '0', 'CIRCLE', '8', layer,
            '10', f'{x:g}', '20', f'{y:g}', '30', '0',
            '40', f'{radius:g}',
        ])

    def line(x1, y1, x2, y2, layer):
        lines.extend([
            '0', 'LINE', '8', layer,
            '10', f'{x1:g}', '20', f'{y1:g}', '30', '0',
            '11', f'{x2:g}', '21', f'{y2:g}', '31', '0',
        ])

    def arc(x, y, radius, start, end, layer):
        lines.extend([
            '0', 'ARC', '8', layer,
            '10', f'{x:g}', '20', f'{y:g}', '30', '0',
            '40', f'{radius:g}',
            '50', f'{start:g}', '51', f'{end:g}',
        ])

    for name, x, y in holes + posts + DRIVER:
        radius = E2_D / 2 if name == 'E2 驱动板' else DIAM / 2
        circle(x, y, radius, 'HOLES')

    # 长圆槽按两段直线和两个半圆输出，槽总长包含圆弧端部。
    radius = SLOT_W / 2
    straight_half = (SLOT_L - SLOT_W) / 2
    for _, x, y in SLOTS:
        top = y + straight_half
        bottom = y - straight_half
        arc(x, top, radius, 0, 180, 'SLOTS')
        line(x - radius, top, x - radius, bottom, 'SLOTS')
        arc(x, bottom, radius, 180, 360, 'SLOTS')
        line(x + radius, bottom, x + radius, top, 'SLOTS')

    for x1, y1, x2, y2 in ((0, 0, 300, 0), (300, 0, 300, 200),
                           (300, 200, 0, 200), (0, 200, 0, 0)):
        line(x1, y1, x2, y2, 'OUTLINE')

    lines.extend(['0', 'ENDSEC', '0', 'EOF', ''])
    (OUT / 'base_plate_trial_mm.dxf').write_text('\n'.join(lines), encoding='ascii')


if __name__ == '__main__':
    holes, zones = mechanical()
    holes += [('角部', x, y) for x, y in A.FEET_XY]
    posts = pcb_holes()
    top = check(holes, posts)
    draw(holes, zones, posts)
    sections(top)
    templates(holes, posts)
    write_dxf(holes, posts)
    with (OUT / 'base_plate_review.csv').open('w', encoding='utf-8-sig', newline='') as f:
        rows = csv.writer(f)
        rows.writerow(['试配版孔组', 'X_mm', 'Y_mm', '孔径或槽宽_mm', 'Y向总长_mm', '依据'])
        for name, x, y in sorted(holes) + posts:
            status = 'M11 机脚沿用角孔' if name == '角部' else 'v0.18 STL 孔心'
            rows.writerow([name, x, y, DIAM, DIAM, 'M12 双内螺纹 PA66' if name.startswith('PCB') else status])
        for name, x, y in DRIVER:
            rows.writerow([name, x, y, E2_D, E2_D, '矢量图推算，试配确认'])
        for name, x, y in SLOTS:
            rows.writerow([name, x, y, SLOT_W, SLOT_L, '长圆槽中心，M3，核对绳平面'])
