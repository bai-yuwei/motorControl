"""M2 板坐标，mm。M12 按 Rev B，M13、M14 为待实测的安装包络。"""
import csv
from contextlib import nullcontext
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import trimesh

import gen_print_parts as P

ROOT = Path(__file__).resolve().parent
ORIGIN = (190, 100)
PLATE_T, WASHER_T, CLEAR_D = 5., .5, 3.4
PCB = (33, 112, 100, 80)
PCB_T, POST_D = 1.6, 6.
BRACKET = (35., 41, 40, 40)
SLOTS = [('E1 支架', BRACKET[0]+x, BRACKET[1]+y) for x in (5, 35) for y in (8, 32)]
SLOT_W, SLOT_L = 3.6, 10
HX = [(145, 163, 'E5'), (231, 12, 'E6')]


def rev_b(x, y):
    """元件朝上，KiCad 图旋转 180°。输入坐标从板左上角向右、向下。"""
    return PCB[0]+PCB[2]-x, PCB[1]+y


@dataclass(frozen=True)
class Mount:
    name: str
    outline: tuple
    holes: tuple
    height: float
    thread: float  # 单端有效牙深
    top: float     # 上螺钉长度
    bottom: float
    plate_d: float
    washer_d: float  # 板下平垫外径

    def engagement(self):
        return self.top-WASHER_T-PCB_T, self.bottom-WASHER_T-PLATE_T


MAIN = Mount('M12', PCB, tuple(rev_b(x,y) for y in (3,77) for x in (3,97)),
             40, 8, 8, 12, CLEAR_D, 7)
# IBT-2 四孔由 PDF 推算，功率端朝 -Y。厚度及散热片位置仅供试配。
DRIVE = Mount('M13', (87, 11.6, 49.657, 49.403),
              tuple((x,y) for x in (92,132) for y in (15,55)), 15, 6, 6, 10, 4, 8)
SINK_DROP = 10.
PLASTIC, STEEL = '#dde4e7', '#698294'


def block(x, y, z, w, d, h):
    return P.box(w, d, h).translate([x, y, z])


def stack(spec):
    """分件保留上下垫片、螺钉及柱两端的盲孔。螺纹用公称圆柱表示。"""
    x, y, w, d = spec.outline
    h = spec.height
    board = block(x, y, h, w, d, PCB_T)
    upper, lower = spec.engagement()
    assert 0 < min(upper, lower) <= max(upper, lower) < spec.thread
    assert 2*spec.thread < h and min(CLEAR_D, spec.plate_d) > 3
    for i, (u,v) in enumerate(spec.holes, 1):
        assert min(u-x, x+w-u, v-y, y+d-v) >= POST_D/2
        def cyl(z0, z1, r):
            return P.hole_v(u, v, z0, z1, r)
        board -= cyl(h-1, h+PCB_T+1, 1.6)
        post = cyl(0, h, POST_D/2) - cyl(-1, spec.thread, 1.5) - cyl(h-spec.thread, h+1, 1.5)
        tag = f'{spec.name} H{i} '
        yield tag+'PA66', post, PLASTIC
        top = h+PCB_T+WASHER_T
        bottom = -PLATE_T-WASHER_T
        yield tag+'尼龙平垫', cyl(h+PCB_T, top, 3)-cyl(h, top+1, 1.6), PLASTIC
        yield tag+'上螺丝', cyl(h-upper, top, 1.5)+cyl(top, top+3, 2.75), STEEL
        yield tag+'下平垫', cyl(bottom, -PLATE_T, spec.washer_d/2)-cyl(bottom-1, 0, 1.6), STEEL
        yield tag+'下螺丝', cyl(bottom, lower, 1.5)+cyl(bottom-3, bottom, 2.75), STEEL
    yield spec.name+' PCB', board, '#137352' if spec == MAIN else '#1463a3'


def electronics():
    for spec in (MAIN, DRIVE):
        yield from stack(spec)
    # 接口从实装坐标表取锚点。只表示外形和插拔方向，不复制元件内部。
    path = Path(__file__).resolve().parents[1]/'hardware/base_board/fabrication/base_board_pos.csv'
    with path.open(encoding='utf-8-sig') as stream:
        pos = {r['Ref']: rev_b(float(r['PosX']), -float(r['PosY'])) for r in csv.DictReader(stream)}
    z = MAIN.height+PCB_T
    x,y = pos['J1']
    yield 'M12 DC', block(x-13.6,y-4.5,z,14,9,11), '#364454'
    for i in range(2,6):
        x,y = pos[f'J{i}']
        yield f'M12 J{i}', block(x-7.6,y-4,z,10.1,10,12), '#388e73'
    for ref in ('J6','J7'):
        x,y = pos[ref]
        yield 'M12 '+ref, block(x-1.27,y-1.27,z,2.54,50.8,8.5), '#313d4d'
    cx = (pos['J6'][0]+pos['J7'][0])/2
    yield 'M12 F411', block(cx-11.25,PCB[1],z+8.5,22.5,53,1.6), '#223243'
    yield 'M12 USB', block(cx-4.5,PCB[1]-1,z+10.1,9,7,3.3), '#b6c4ce'
    for ref in [f'J{i}' for i in range(8,16)] + ['JP17','JP18','JP19']:
        x,y = pos[ref]
        if ref in ('J8','J9','J10'):
            width, depth = 10.16, 5.08 if ref == 'J10' else 2.54
        else:
            pins = 2 if ref.startswith('JP') else 5 if ref in ('J11','J12') else 4
            width, depth = 2.54, pins*2.54
        yield 'M12 '+ref, block(x+1.27-width,y-1.27,z,width,depth,8.5), '#384857'
    h = DRIVE.height
    yield 'M13 散热片假设', block(88,19,h-SINK_DROP,48,30,SINK_DROP), '#344352'
    yield 'M13 功率端', block(101,11.6,h+PCB_T,20,10,13), '#368968'
    yield 'M13 排针', block(107,53,h+PCB_T,10,5,9), '#364454'
    for x,y,sensor in HX:
        yield 'M14 '+sensor+' 绝缘座', block(x,y,0,40,30,4), '#b6c8d2'
        yield 'M14 '+sensor+' HX711', block(x+2,y+2,4,36,26,PCB_T), '#285d83'


def base_fasteners(holes):
    """板下紧固件。门架和 E1 从上穿，其余从板底向上锁入嵌件。"""
    z = -PLATE_T-WASHER_T
    for i,(name,x,y) in enumerate(holes+SLOTS,1):
        def cyl(a,b,r):
            return P.hole_v(x,y,a,b,r)
        tag = f'M8 {name} {i} '
        r = 4 if name=='E1 支架' else 3 if name=='导轮立柱' else 3.5
        yield tag+'下平垫', cyl(z,-PLATE_T,r)-cyl(z-1,0,1.6), STEEL
        if name in ('门架','E1 支架'):
            h,length = (P.FOOT_T,16) if name=='门架' else (1.5,12)
            radius = 5.5/np.sqrt(3)
            nut = P.M.Manifold.cylinder(2.4,radius,radius,6).translate([x,y,z-2.4])
            yield tag+'螺母', nut-cyl(z-3,z+1,1.5), STEEL
            bolt = cyl(h-length,h,1.5)+cyl(h,h+3,2.75)
        else:
            bolt = cyl(z,z+10,1.5)+cyl(z-3,z,2.75)
        yield tag+'螺丝', bolt, STEEL


def cut_plate(mechanical, feet):
    plate = block(0,0,-PLATE_T,300,200,PLATE_T)
    for x,y in list(feet)+[(x,y) for _,x,y in mechanical]:
        plate -= P.hole_v(x,y,-PLATE_T-1,1,CLEAR_D/2)
    for spec in (MAIN, DRIVE):
        for x,y in spec.holes:
            plate -= P.hole_v(x,y,-PLATE_T-1,1,spec.plate_d/2)
    for _,x,y in SLOTS:
        span = (SLOT_L-SLOT_W)/2
        plate -= P.M.Manifold.batch_hull([P.hole_v(x,y+t,-PLATE_T-1,1,SLOT_W/2)
                                          for t in (-span,span)])
    return plate


NAMES = {'joint_frame': '门架', 'e6_base': 'E6 固定座', 'guide_post': '导轮立柱',
         'sheath_clamp': '卡箍', 'sensor_mount': 'E5 支座'}


def mechanical(assembly_parts, verify_pack=False):
    """比对送印方向变换前后的三角面，用离底 0.25 mm 处的闭合轮廓找孔。"""
    holes, zones = [], []
    parts = assembly_parts + [('e6_base.stl', None, (0, 0, 0), '')]
    with (ZipFile(ROOT / 'FDM_v018.zip') if verify_pack else nullcontext()) as z:
        for filename, rotation, pos, _ in parts:
            name = Path(filename).stem
            if name not in NAMES:
                continue
            assert rotation is None and pos[2] == 0
            mesh = trimesh.load_mesh(ROOT / 'stl' / filename)
            if verify_pack:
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
                xy = e.discrete(section.vertices)[:, :2] + ORIGIN + pos[:2]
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
