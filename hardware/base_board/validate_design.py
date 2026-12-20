"""Independent checks on the saved KiCad 10 outputs. Run after ERC, refill and DRC."""
import csv
import json
import re
from collections import Counter
from board_parts import parts, ROOT, NET, CATALOG
from power_routes import power_routes

FROZEN = """GND +12V_BUS +5V +3V3 RPWM LPWM ENC_A ENC_B I2C_SCL I2C_SDA
HX1_DT HX1_SCK HX2_DT HX2_SCK R_IS_ADC L_IS_ADC FSR_ADC UART_TX UART_RX SWDIO
SWCLK SW_NODE FB COMP FREQ BST""".split()


def read(name):
    return (ROOT/name).read_text(encoding='utf-8-sig')


def check_routing(pcb):
    expected, holes = [], []

    def track(n, layer, w, *pts):
        for a,b in zip(pts,pts[1:]):
            expected.append((n,layer,w,*a,*b))

    def via(n,x,y):
        holes.append((n,x,y))

    power_routes(track,via)
    routes = json.loads(read('signal_routes.json'))
    for path in routes['tracks']:
        track(*path)
    for v in routes['vias']:
        via(*v)
    actual = [(n,l,float(w),*map(float,(a+' '+b).split())) for a,b,w,l,n in re.findall(
        r'\(segment\s+\(start ([^)]+)\)\s+\(end ([^)]+)\)\s+\(width ([^)]+)\)\s+\(layer "(.)\.Cu"\)\s+\(net "([^"]+)"',pcb)]
    drills = [(n,float(x),float(y)) for x,y,n in re.findall(
        r'\(via\s+\(at (\S+) ([^)]+)\)\s+\(size 0.65\)\s+\(drill 0.3\)\s+\(layers "F.Cu" "B.Cu"\)\s+\(net "([^"]+)"',pcb)]
    def normalized(rows):
        return Counter(tuple(round(v,5) if isinstance(v,float) else v for v in row) for row in rows)
    for saved,plan in [(actual,expected),(drills,holes)]:
        assert normalized(saved)==normalized(plan), (normalized(saved)-normalized(plan),normalized(plan)-normalized(saved))
    assert min(w for n,l,w,*_ in actual if n in ('M+','M-')) >= 3
    assert min(w for n,l,w,*_ in actual if n in ('+12V_RAW','FUSED','+12V_SW')) >= 2
    assert pcb.count('\n\t(zone\n') == 2 and pcb.count('(filled_polygon') >= 2
    return len(actual),len(drills)


def validate():
    assert set(NET)==set(FROZEN+'+12V_RAW +12V_SW R_IS L_IS R_EN L_EN M+ M- FUSED BUCK_EN CORE_5V COMP_RC'.split())
    lane = read('base_board_lane.kicad_pcb')
    assert re.findall(r'^  \(net \d+ "([^"]+)"',lane,re.M) == FROZEN
    links = re.findall(r'\(footprint "([^"]+)"',lane)
    assert Counter(links)=={'base_board_local:Lane_THT':52,'base_board_local:Lane_SMD':30,'base_board_local:Lane_M3':4}
    assert len(set(re.findall(r'\(property "Reference" "([^"]+)"',lane)))==86
    assert '(gr_rect (start 0 0) (end 100 80)' in lane
    pcb = read('base_board.kicad_pcb')
    assert re.search(r'\(gr_rect\s+\(start 0 0\)\s+\(end 100 80\)[^"]+"Edge.Cuts"',pcb)
    assert '(thickness 1.6)' in pcb and len(re.findall(r'\(\d+ "[FB].Cu" signal',pcb))==2
    assert 'D22:' not in lane+pcb
    rows=list(csv.DictReader(read('netlist.csv').splitlines()))
    frozen={(r['reference'],r['pad']):r['net'] for r in rows}
    assert len(frozen)==len(rows)==169
    planned={(r,str(i)):n for r,p in parts.items() for i,n in enumerate(p.nets,1)}
    assert planned==frozen
    for r,nets in {'U1':'SW_NODE BUCK_EN COMP FB GND FREQ +12V_BUS BST GND',
                   'D1':'+12V_BUS +12V_SW','D2':'SW_NODE GND','R5':'+12V_BUS BUCK_EN',
                   'R6':'GND BUCK_EN','JP19':'+5V CORE_5V','J1':'+12V_RAW GND -',
                   'J8':'+3V3 SWDIO SWCLK GND'}.items():
        assert parts[r].nets==nets.split()
    assert parts['R5'].value=='100k' and parts['R6'].value=='24.9k'
    assert {r for r,p in parts.items() if p.dnp}=={'C7','R13','J16'}
    assert len(parts)==57 and len(CATALOG)==25
    exported={}
    for group in read('base_board.net').split('\n\t(nets')[1].split('\n\t\t(net\n')[1:]:
        name=re.search(r'\(name "([^"]+)"',group)[1]
        for key in re.findall(r'\(node\s+\(ref "([^"]+)"\)\s+\(pin "([^"]+)"',group):
            assert key not in exported
            exported[key]=name
    assert {k:('-' if v.startswith('unconnected-') else v) for k,v in exported.items()}==frozen
    saved={}
    refs=set()
    for fp in re.findall(r'\n\t\(footprint (.*?)\n\t\)',pcb,re.S):
        r=re.search(r'\(property "Reference" "([^"]+)"',fp)[1]
        assert r not in refs and fp.startswith('"'+parts[r].footprint+'"')
        refs.add(r)
        for num,body in re.findall(r'\(pad "(\d+)".*?\n(.*?)\n\t\t\)',fp,re.S):
            saved[r,num]=re.search(r'\(net "([^"]+)"',body)[1]
    assert saved==exported and refs==set(parts)
    for lib in links+[p.footprint for p in parts.values()]:
        if lib.startswith('base_board_local:'):
            assert (ROOT/'base_board_local.pretty'/(lib.split(':')[1]+'.kicad_mod')).is_file()
    segments,vias=check_routing(pcb)
    for name in ('base_board','base_board_lane'):
        report=read(name+'_drc.txt')
        for group in ['DRC violations','unconnected pads','Footprint errors']:
            assert 'Found 0 '+group in report,(name,group)
    assert 'ERC messages: 0' in read('base_board_erc.txt')
    snapshot=list(csv.DictReader(read('fabrication/lcsc_20261220.csv').splitlines()))
    assert {row['立创编号'] for row in snapshot}==set(CATALOG)-{''}
    for row in snapshot:
        assert CATALOG[row['立创编号']]==(row['型号'],row['商城封装'],row['商品链接'])
    print(f'D22 OK: {len(refs)} footprints, {len(NET)} routed nets, {len(saved)} pads, {segments} segments, {vias} vias. Lane 26/86 OK.')


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('Run without -O to enable validation.')
    validate()


