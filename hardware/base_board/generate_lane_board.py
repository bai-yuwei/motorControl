"""D22 connectivity coupon. Probe coordinates are test points, not device pinouts."""
from pathlib import Path

OUT = Path(__file__).with_name("base_board_lane.kicad_pcb")

# This is the frozen D22 lane list.  Keep spelling and order stable because the
# order also defines the lane Y coordinates and the generated net numbers.
NETS = [
    "GND", "+12V_BUS", "+5V", "+3V3", "RPWM", "LPWM", "ENC_A", "ENC_B",
    "I2C_SCL", "I2C_SDA", "HX1_DT", "HX1_SCK", "HX2_DT", "HX2_SCK",
    "R_IS_ADC", "L_IS_ADC", "FSR_ADC", "UART_TX", "UART_RX", "SWDIO",
    "SWCLK", "SW_NODE", "FB", "COMP", "FREQ", "BST",
]
N = {name: index for index, name in enumerate(NETS, 1)}
Y = {name: 4 + index * 2.8 for index, name in enumerate(NETS)}

counter = 0

def one(ref, value, x, y, net, p='1', through=True):
    global counter
    counter += 1
    return probe('THT' if through else 'SMD',f'TP{counter}', f'{ref}.{p} {net}',x,y,net)


def probe(kind, ref, value, x, y, net=None):
    name = 'Lane_' + kind
    raw = (OUT.parent/'base_board_local.pretty'/(name+'.kicad_mod')).read_text(encoding='utf8')
    raw = raw.replace(f'(footprint "{name}"', f'(footprint "base_board_local:{name}"',1)
    raw = raw.replace('(layer "F.Cu")', f'(layer "F.Cu")(at {x} {y})',1)
    raw = raw.replace('REF**',ref).replace(f'"Value" "{name}"', f'"Value" "{value}"')
    raw = raw.replace('(effects', '(hide yes)(effects')
    if net:
        raw = raw.replace('(size 1.6 1.6)',f'(size 1.6 1.6)(net {N[net]} "{net}")')
    return raw


out = [
    '(kicad_pcb (version 20240108) (generator pcbnew)',
    '  (general (thickness 1.6))',
    '  (paper "A4")',
    '  (layers (0 "F.Cu" signal) (31 "B.Cu" signal) '
    '(36 "B.SilkS" user "b.silkscreen") (37 "F.SilkS" user "f.silkscreen") '
    '(44 "Edge.Cuts" user))',
    '  (setup (pad_to_mask_clearance 0))',
]
for n in NETS: out.append(f'  (net {N[n]} "{n}")')

for n in NETS:
    y = Y[n]
    # Each lane probe is a separate one-pin footprint.  The net, rather than
    # an artificial 1..26 pad number, identifies the signal on this board.
    out.append(one('J_F411', 'F411_SIGNAL_BREAKOUT', 8, y, n, '1'))
    out.append(one('J_TARGET_'+n.replace('+','P'), 'SIGNAL_TARGET', 92, y, n))
    out.append(f'  (segment (start 8 {y:.3f}) (end 92 {y:.3f}) '
               f'(width {1.0 if n in ("GND", "+12V_BUS", "+5V") else 0.3}) '
               f'(layer "F.Cu") (net {N[n]}))')

# Probe IDs are coupon-only. Keep both bus probes on the frozen lane.
u_pads = [('1', 'SW_NODE'), ('2', '+12V_BUS'), ('3', 'COMP'), ('4', 'FB'),
          ('5', 'GND'), ('6', 'FREQ'), ('7', '+12V_BUS'), ('8', 'BST')]
for pad, net in u_pads:
    out.append(one('BUCK_PROBE', 'LANE', 35, Y[net], net, pad, False))
for ref, n1, n2, x in [
    ('L1', 'SW_NODE', '+5V', 45), ('D2', 'SW_NODE', 'GND', 50),
    ('R_FB1', '+5V', 'FB', 55), ('R_FB2', 'FB', 'GND', 60),
    ('R_FREQ', 'FREQ', 'GND', 65), ('R_COMP', 'COMP', 'GND', 70),
    ('C_IN1', '+12V_BUS', 'GND', 75), ('C_IN2', '+12V_BUS', 'GND', 80),
    ('C_OUT1', '+5V', 'GND', 85), ('C_OUT2', '+5V', 'GND', 88),
    ('C_BST', 'BST', 'SW_NODE', 91),
]:
    out.append(one(ref, ref, x, Y[n1], n1, '1', False))
    out.append(one(ref, ref, x, Y[n2], n2, '2', False))
for i,(x,y) in enumerate([(4,4),(96,4),(4,76),(96,76)],1):
    out.append(probe('M3', f'H{i}', 'M3', x, y))
out += ['  (gr_rect (start 0 0) (end 100 80) (stroke (width 0.2) (type default)) (fill none) (layer "Edge.Cuts"))','  (gr_text "D22 BASE BOARD - LANE VALIDATION" (at 50 78) (layer "F.SilkS") (effects (font (size 1.2 1.2) (thickness 0.2))))',')']
OUT.write_text('\n'.join(out)+'\n',encoding='utf-8')
print(f"generated {OUT} with {len(NETS)} frozen nets and {sum(line.count('(footprint ') for line in out)} footprint instances")
