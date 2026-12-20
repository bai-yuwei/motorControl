"""Generate a single-sheet editable D22 schematic and project symbol library."""
from board_parts import ROOT, SHEET, SHARE, parts, uid, LEFT, RIGHT, CATALOG

FONT = '(effects (font (size 1.27 1.27)))'
PINS = {
    'J1': 'CENTER SLEEVE BREAK', 'J2': 'RETURN FUSED', 'J3': 'B+ B-',
    'J4': 'M+ M-', 'J5': 'M+ M-', 'J6': LEFT, 'J7': RIGHT,
    'J8': '3V3 DIO CLK GND', 'J9': 'VREF GND DIO CLK',
    'J10': 'VCC GND R_IS L_IS R_EN L_EN RPWM LPWM',
    'J11': 'VCC VDD GND DT SCK', 'J12': 'VCC VDD GND DT SCK',
    'J13': 'VCC GND A B', 'J14': 'VCC GND SCL SDA', 'J15': 'VREF GND TX RX',
    'J16': 'VCC SIGNAL', 'U1': 'SW EN COMP FB GND FREQ VIN BST EP',
    'D1': 'K A', 'D2': 'K A',
}
layers, library, used = [], {}, set()


def mm(x):
    return f'{1.27*x:.4f}'


def xy(x, y):
    return f'{mm(x)} {mm(y)}'


def prop(k, v, x, y, hide=False):
    return f'(property "{k}" "{v}" (at {xy(x,y)} 0) {"(hide yes)" if hide else ""} {FONT})'


def line(points, fill="none"):
    pts = ' '.join(f'(xy {xy(x,y)})' for x,y in points)
    return f'(polyline (pts {pts}) (stroke (width 0.254) (type default)) (fill (type {fill})))'


def rect(x,y,a,b,fill='background'):
    return f'(rectangle (start {xy(x,y)}) (end {xy(a,b)}) (stroke (width 0.254) (type default)) (fill (type {fill})))'


def circle(x,y,r):
    return f'(circle (center {xy(x,y)}) (radius {mm(r)}) (stroke (width 0.254) (type default)) (fill (type none)))'


def symbol(ref, p):
    k = p.kind
    name = k
    pins, shapes = [], []
    prefix = ref.rstrip('0123456789')
    names = PINS.get(ref, '').split()
    show = False
    if k == 'U':
        name, show = 'MP1584EN', True
        shapes = [rect(-8,10,8,-10)]
        pins = [(11,8,'output'),(-11,4,'input'),(-11,0,'passive'),(-11,-4,'input'),
                (-11,-8,'power_in'),(11,-4,'passive'),(-11,8,'power_in'),(11,4,'passive'),(11,-8,'power_in')]
    elif k == 'H':
        shapes = [circle(0,0,1.6),circle(0,0,1)]
    elif k == 'TP':
        shapes = [circle(0,0,1)]
        pins = [(-4,0,'passive')]
    elif names and k != 'D':
        show = True
        name = 'Port_' + ref
        n = len(names)
        shapes = [rect(-5,2,5,1-3*(n-1)-3)]
        pins = [(-8,-3*i,'passive') for i in range(n)]
    else:
        pins = [(-6,0,'passive'),(6,0,'passive')]
        if k in ('C','BULK'):
            shapes = [line([(x,-1.6),(x,1.6)]) for x in (-.45,.45)]
            shapes += [line([(3*i,0),(.45*i,0)]) for i in (-1,1)]
        elif k == 'D':
            shapes = [line([(-1.4,0),(1.4,1.7),(1.4,-1.7),(-1.4,0)]),
                      line([(-2,-1.2),(-2,-1.7),(-1.4,-1.7),(-1.4,1.7),(-.8,1.7),(-.8,1.2)]),
                      line([(-3,0),(3,0)])]
        elif k == 'L':
            for j in (-2.25,-.75,.75,2.25):
                shapes.append(f'(arc (start {xy(j-.75,0)}) (mid {xy(j,.75)}) (end {xy(j+.75,0)}) (stroke (width 0.254)(type default))(fill(type none)))')
        else:
            shapes = [rect(-3,1,3,-1)]
            if k == 'PPTC':
                shapes.append(line([(-3,0),(3,0)]))
            if prefix == 'JP':
                name = 'Jumper'
                shapes = [line([(-3,0),(-1.8,0)]),circle(-1.4,0,.4),circle(1.4,0,.4),
                          line([(1.8,0),(3,0)]),line([(-1.2,.4),(1.2,1.5)])]
    glyph = ''.join(shapes)
    pintext = ''
    for i,(x,y,typ) in enumerate(pins,1):
        label = names[i-1] if names else '~'
        pintext += f'(pin {typ} line (at {xy(x,y)} {0 if x<0 else 180}) (length 3.81) (name "{label}" {FONT}) (number "{i}" {FONT}))\n'
    library[name] = f'''(symbol "{name}"
      (pin_names (offset 1.016) {"" if show else "(hide yes)"})
      (exclude_from_sim no)(in_bom yes)(on_board yes)
      {prop("Reference",prefix,0,4)} {prop("Value",name,0,-4)}
      {prop("Footprint",p.footprint,0,0,True)}
      (symbol "{name}_0_1" {glyph})
      (symbol "{name}_1_1" {pintext}))'''
    return 'BaseBoard:'+name, pins, (10 if k=='U' else 2)


def attach(ref, i, x, y, direction, net):
    key = ref + str('.') + str(i)
    if net == '-':
        layers.append(f'(no_connect (at {xy(x,y)}) (uuid "{uid(key+"nc")}"))')
        return
    b = x+direction*4
    layers.append(f'''(wire (pts (xy {xy(x,y)}) (xy {xy(b,y)})) (stroke (width 0)(type default))(uuid "{uid(key+"w")}"))
    (global_label "{net}" (shape bidirectional) (at {xy(b,y)} {180 if direction<0 else 0})
    (effects (font (size 1.016 1.016))(justify {"right" if direction<0 else "left"})) (uuid "{uid(key+"g")}"))''')


def put(ref,x,y):
    assert ref not in used
    used.add(ref)
    if ref.startswith('#'):
        lib,pins,top = 'power:PWR_FLAG', [(0,0,'power_out')], 1
        val,fp,dnp,nets,extra = 'PWR_FLAG','',False,['GND' if ref.endswith('1') else '+12V_BUS'],''
    else:
        p = parts[ref]
        lib,pins,top = symbol(ref,p)
        val,fp,dnp,nets = p.value,p.footprint,p.dnp,p.nets
        extra = prop('LCSC',p.code,x,y,True)+prop('Description',p.role,x,y,True)+prop('Datasheet',CATALOG[p.code][2],x,y,True)
    assert len(nets) == len(pins)
    ids = ''
    for i,(dx,dy,typ) in enumerate(pins,1):
        ids += f'(pin "{i}" (uuid "{uid(ref+"pin"+str(i))}"))'
        attach(ref,i,x+dx,y-dy,-1 if dx<=0 else 1,nets[i-1])
    layers.append(f'''(symbol (lib_id "{lib}") (at {xy(x,y)} 0) (unit 1)
        (exclude_from_sim no)(in_bom {"no" if ref.startswith(("H","TP")) else "yes"})(on_board yes)(dnp {"yes" if dnp else "no"})(uuid "{uid(ref)}")
        {prop("Reference",ref,x,y-top-4,ref.startswith("#"))}
        {prop("Value",val,x,y-top-1.8)}{prop("Footprint",fp,x,y,True)}{extra}
        {ids} (instances (project "base_board" (path "/{SHEET}" (reference "{ref}") (unit 1)))))''')


def note(x,y,s,size=1.5):
    layers.append(f'(text "{s}" (exclude_from_sim no) (at {xy(x,y)} 0)(effects (font (size {size} {size}))(justify left))(uuid "{uid(s)}"))')


def column(x, header, items):
    note(x-27,16,header,2)
    for y,ref in items:
        put(ref,x+(6 if ref.startswith('J') and not ref.startswith('JP') else 0),y)


def stack(start,refs,step=13):
    return [(start+i*step,r) for i,r in enumerate(refs.split())]


column(41,'01   /   INPUT + DRIVE',[(29,'J1'),(45,'F1'),(58,'J2'),(73,'D1'),(86,'J3'),(100,'J4'),
    (114,'J5'),(128,'J10'),(161,'JP17'),(174,'JP18'),(187,'JP19'),(201,'#FLG01'),(212,'#FLG02')])
column(103,'02   /   MP1584EN   5 V',[(38,'U1')]+stack(60,'C1 C2 C3 D2 L1 C4 C5 R5 R6 R4 TP1 TP2 TP3'))
column(165,'03   /   CONTROL + SENSE',stack(29,'R1 R2 C6 R3 C7 R11 C8 R12 C9 R14 R15 R16 R17 R13'))
column(227,'04   /   WEACT F411 V3.1',[(29,'J6'),(98,'J7'),(168,'J8'),(186,'J9')])
column(289,'05   /   FIELD I/O',[(29,'J11'),(52,'J12'),(75,'J13'),(95,'J14'),(115,'J15'),(135,'J16')]+stack(149,'R7 R8 R9 R10'))
for i in range(4):
    put('H'+str(i+1),136+14*i,215)
note(184,200,'J2   External DC switch   /   fit JP17 + JP18 only after safe PWM check',1.12)
note(184,204,'JP19 OPEN for USB power   /   J15 and J9 pin 1 = 3V3 reference only',1.12)
note(184,208,'J6 / J7 pin 1 at USB end   /   J8 under module',1.12)
assert set(parts) == used - {'#FLG01','#FLG02'}
power = (SHARE/'symbols/power.kicad_sym').read_text(encoding='utf8')
start = power.index('\n\t(symbol "PWR_FLAG"')
flag = power[start:power.index('\n\t)',start)+3].replace('"PWR_FLAG"','"power:PWR_FLAG"',1)
embedded = '\n'.join(v.replace('(symbol "', '(symbol "BaseBoard:',1) for v in library.values())
(ROOT/'BaseBoard.kicad_sym').write_text('(kicad_symbol_lib (version 20251024) (generator kicad_symbol_editor)\n'+'\n'.join(library.values())+'\n)\n',encoding='utf8')
(ROOT/'base_board.kicad_sch').write_text(f'''(kicad_sch (version 20260306) (generator eeschema)
 (uuid "{SHEET}") (paper "A3")
 (title_block (title "D22   /   STM32F411 motor controller carrier") (rev "B")
 (comment 1 "12 V DC   |   5 V / 1 A validation target   |   3.3 V I/O")
 (comment 2 "ENGINEERING SAMPLE    -    Verify module pinouts before assembly"))
 (lib_symbols {embedded} {flag})
 {chr(10).join(layers)}
 (sheet_instances (path "/" (page "1"))))
''',encoding='utf8')




