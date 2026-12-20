"""Build the Rev B carrier with KiCad 10's bundled Python and footprint loader."""
import json
import re
import pcbnew as k
from board_parts import CATALOG, NET, ROOT, SHARE, SHEET, parts, uid

mm = k.FromMM
def point(x, y):
    return k.VECTOR2I(mm(x), mm(y))


board = k.BOARD()
board.SetCopperLayerCount(2)
title = k.TITLE_BLOCK()
title.SetTitle("D22 STM32F411 carrier")
title.SetRevision("B")
board.SetTitleBlock(title)
board.GetDesignSettings().SetBoardThickness(mm(1.6))
outline = k.PCB_SHAPE(board)
outline.SetShape(k.SHAPE_T_RECT)
outline.SetStart(point(0, 0))
outline.SetEnd(point(100, 80))
outline.SetLayer(k.Edge_Cuts)
outline.SetWidth(mm(.05))
board.Add(outline)
nets = {}
netlist = (ROOT/'base_board.net').read_text(encoding='utf8')
nc = {(ref,num):name for name,num,ref in re.findall(
    r'\(name "(unconnected-.*?-Pad(\d+)\))"\)\s+\(class "[^"]+"\)\s+\(node\s+\(ref "(.*?)"\)', netlist)
}
for name in list(NET)+list(nc.values()):
    net = k.NETINFO_ITEM(board, name)
    board.Add(net)
    nets[name] = net


def style(t, x, y, size=.8, angle=0):
    t.SetPosition(point(x,y))
    t.SetTextAngle(k.EDA_ANGLE(angle,k.DEGREES_T))
    t.SetTextSize(point(size,size))
    t.SetTextThickness(mm(max(.12,size*.155)))


def label(s,x,y,size=.8,angle=0):
    t = k.PCB_TEXT(board)
    t.SetText(s)
    t.SetLayer(k.F_SilkS)
    style(t,x,y,size,angle)
    board.Add(t)


from silk import REFS as refs, legends
legends(label)
for ref,p in parts.items():
    lib,name = p.footprint.split(':')
    folder = ROOT if lib=='base_board_local' else SHARE/'footprints'
    fp = k.FootprintLoad(str(folder/(lib+'.pretty')), name)
    assert fp, p.footprint
    fp.SetFPIDAsString(p.footprint)
    if ref == 'F1':
        # KiCad 10 ships no STEP for the fuse. Same-case proxy for preview only.
        model = fp.Models()[0]
        model.m_Filename = model.m_Filename.replace('Fuse.3dshapes/Fuse_', 'Capacitor_SMD.3dshapes/C_')
    fp.SetReference(ref)
    fp.SetValue(p.value)
    for field,value in (('LCSC',p.code),('Datasheet',CATALOG[p.code][2]),('Description',p.role)):
        fp.SetField(field,value)
        fp.GetField(field).SetVisible(False)
    fp.SetDNP(p.dnp)
    fp.SetPath(k.KIID_PATH('/'+SHEET+'/'+uid(ref)))
    fp.SetPosition(point(p.x,p.y))
    fp.SetOrientationDegrees(p.angle)
    fp.Reference().SetVisible(ref in refs)
    if ref in refs:
        style(fp.Reference(),*refs[ref])
    fp.Value().SetVisible(False)
    board.Add(fp)
    seen = set()
    for pad in fp.Pads():
        num = pad.GetNumber()
        if not num:
            continue
        seen.add(int(num))
        signal = p.nets[int(num)-1]
        if signal == '-':
            signal = nc[ref,num]
        pad.SetNet(nets[signal])
    assert seen == set(range(1,len(p.nets)+1)), (ref,seen)

def track(net,layer,width,*points):
    for start,end in zip(points,points[1:]):
        t = k.PCB_TRACK(board)
        t.SetLayer(k.F_Cu if layer=='F' else k.B_Cu)
        t.SetNet(nets[net])
        t.SetStart(point(*start))
        t.SetEnd(point(*end))
        t.SetWidth(mm(width))
        board.Add(t)


def via(net,x,y):
    v = k.PCB_VIA(board)
    v.SetPosition(point(x,y))
    v.SetWidth(mm(.65))
    v.SetDrill(mm(.30))
    v.SetLayerPair(k.F_Cu,k.B_Cu)
    v.SetNet(nets[net])
    board.Add(v)


for layer in [k.F_Cu,k.B_Cu]:
    z = k.ZONE(board)
    z.SetLayer(layer)
    z.SetNet(nets['GND'])
    z.SetLocalClearance(mm(.25))
    z.SetMinThickness(mm(.25))
    z.SetPadConnection(k.ZONE_CONNECTION_FULL)
    poly = z.Outline()
    poly.NewOutline()
    for x,y in [(0,0),(100,0),(100,80),(0,80)]:
        poly.Append(mm(x),mm(y))
    board.Add(z)

from power_routes import power_routes
power_routes(track,via)
routes = json.loads((ROOT/'signal_routes.json').read_text(encoding='utf8'))
for path in routes['tracks']:
    track(*path)
for drill in routes['vias']:
    via(*drill)
k.SaveBoard(str(ROOT/'base_board.kicad_pcb'),board)


