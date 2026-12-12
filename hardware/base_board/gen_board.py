# -*- coding: utf-8 -*-
"""
base_board KiCad 板生成脚本（D18 / 步骤③ 3.2）
用 KiCad 自带 Python（pcbnew）加载真实库封装，按 design_notes.md 网表放置元件并连网络。
运行：D:/KiCad/bin/python.exe hardware/base_board/gen_board.py
产物：hardware/base_board/base_board.kicad_pcb

F411 排母映射依据（已核对 datasheets/weact_f411 PinoutDiagram）：
  左列（USB 朝上，顶→底）：B12 B13 B14 B15 A8 A9 A10 A11 A12 A15 B3 B4 B5 B6 B7 B8 B9 5V GND 3V3
  右列（顶→底）：5V GND 3V3 B10 B2 B1 B0 A7 A6 A5 A4 A3 A2 A1 A0 C15 C14 C13 RST VBAT
  PinSocket_2x20 封装：奇数 pad 在 x=0 列（本板取右列），偶数 pad 在 x=-2.54 列（本板取左列），
  行 r（0 起）：pad(2r+1)=右列第 r 行，pad(2r+2)=左列第 r 行。
  例：A8=左列第4行→pad10；A5=右列第9行→pad19；5V右=pad1；3V3左=pad40。
  SWDIO/SWCLK（PA13/14）不在 2×20 排针上——ST-Link 直插 F411 底部 SWD 排针，本板不设 J_SWD。
"""
import math
import os
import pcbnew

KICAD_FP = r"D:\KiCad\share\kicad\footprints"
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "base_board.kicad_pcb")

NETS = [
    "+12V_RAW", "+12V_SW", "+12V_BUS", "GND", "+5V", "+3V3",
    "RPWM", "LPWM", "ENC_A", "ENC_B", "I2C_SCL", "I2C_SDA",
    "HX_SCK", "HX_DT", "R_IS_ADC", "L_IS_ADC", "FSR_ADC",
    "UART_TX", "UART_RX", "R_IS_RAW", "L_IS_RAW", "M+", "M-",
    "LC_E+", "LC_E-", "LC_S+", "LC_S-",
    "SW_NODE", "FB_NODE", "COMP_NODE", "BST", "EN_NODE", "FREQ_NODE", "EN_BTS",
]

# F411 排母 pad→net（按上述核对过的映射）
F411 = {
    "10": "RPWM",     # A8  左4行
    "12": "LPWM",     # A9  左5行
    "32": "I2C_SCL",  # B8  左15行
    "34": "I2C_SDA",  # B9  左16行
    "36": "+5V",      # 5V  左17行
    "38": "GND",      # GND 左18行
    "40": "+3V3",     # 3V3 左19行
    "1": "+5V",       # 5V  右0行
    "3": "GND",       # GND 右1行
    "5": "+3V3",      # 3V3 右2行
    "11": "HX_DT",    # B1  右5行
    "13": "HX_SCK",   # B0  右6行
    "15": "ENC_B",    # A7  右7行
    "17": "ENC_A",    # A6  右8行
    "19": "R_IS_ADC", # A5  右9行（PA5，KEY 冲突修正）
    "21": "FSR_ADC",  # A4  右10行
    "23": "UART_RX",  # A3  右11行
    "25": "UART_TX",  # A2  右12行
    "27": "L_IS_ADC", # A1  右13行
}

# BTS7960 2x04 排母：奇数 pad=模块 A 排（VCC/R_IS/R_EN/RPWM），偶数 pad=B 排（GND/L_IS/L_EN/LPWM）
BTS = {
    "1": "+5V",       # VCC
    "3": "R_IS_RAW",  # R_IS
    "5": "EN_BTS",    # R_EN
    "7": "RPWM",      # RPWM
    "2": "GND",       # GND
    "4": "L_IS_RAW",  # L_IS
    "6": "EN_BTS",    # L_EN
    "8": "LPWM",      # LPWM
}

# (ref, value, lib, name, x, y, {pad:net})
PARTS = [
    # ---- 电源区（左上）----
    ("J1", "DC-005", "Connector_BarrelJack", "BarrelJack_Horizontal", 122, 110,
     {"1": "+12V_RAW", "2": "GND", "3": "GND"}),
    ("SW1", "KCD1", "Connector_PinHeader_2.54mm", "PinHeader_1x02_P2.54mm_Vertical", 122, 122,
     {"1": "+12V_RAW", "2": "+12V_SW"}),
    ("D1", "SS54", "Diode_SMD", "D_SMA", 132, 122,
     {"1": "+12V_BUS", "2": "+12V_SW"}),          # 1=K 阴极→BUS，2=A 阳极←开关
    ("C_IN", "100uF/25V", "Capacitor_THT", "CP_Radial_D6.3mm_P2.50mm", 118, 134,
     {"1": "+12V_BUS", "2": "GND"}),
    ("U1", "MP1584EN", "Package_SO", "SOIC-8_3.9x4.9mm_P1.27mm", 136, 110,
     {"1": "SW_NODE", "2": "EN_NODE", "3": "COMP_NODE", "4": "FB_NODE",
      "5": "GND", "6": "FREQ_NODE", "7": "+12V_BUS", "8": "BST"}),
    ("R_EN1", "100k", "Resistor_SMD", "R_0805_2012Metric", 128, 104,
     {"1": "+12V_BUS", "2": "EN_NODE"}),          # EN 分压（EN 耐压 6V，禁直连 12V）
    ("R_EN2", "33k", "Resistor_SMD", "R_0805_2012Metric", 128, 108,
     {"1": "EN_NODE", "2": "GND"}),
    ("R_FREQ", "330k", "Resistor_SMD", "R_0805_2012Metric", 144, 104,
     {"1": "FREQ_NODE", "2": "GND"}),             # 160kHz 档
    ("C_BST", "100nF", "Capacitor_SMD", "C_0805_2012Metric", 144, 108,
     {"1": "BST", "2": "SW_NODE"}),
    ("C_COMP", "100nF", "Capacitor_SMD", "C_0805_2012Metric", 128, 112,
     {"1": "COMP_NODE", "2": "GND"}),
    ("R_FB1", "52.3k", "Resistor_SMD", "R_0805_2012Metric", 144, 112,
     {"1": "+5V", "2": "FB_NODE"}),               # 0.8*(1+52.3/10)≈5.0V
    ("R_FB2", "10k", "Resistor_SMD", "R_0805_2012Metric", 144, 116,
     {"1": "FB_NODE", "2": "GND"}),
    ("L1", "22uH", "Inductor_THT", "L_Axial_L12.0mm_D5.0mm_P7.62mm_Vertical_Fastron_MISC", 160, 108,
     {"1": "SW_NODE", "2": "+5V"}),
    ("D2", "SS34", "Diode_SMD", "D_SMA", 152, 120,
     {"1": "SW_NODE", "2": "GND"}),               # 续流：K=SW，A=GND
    ("C_OUT", "22uF/25V", "Capacitor_THT", "CP_Radial_D5.0mm_P2.00mm", 168, 120,
     {"1": "+5V", "2": "GND"}),
    # ---- 功率端子（左下）----
    ("J_PWR", "B+/B-", "TerminalBlock", "TerminalBlock_MaiXu_MX126-5.0-02P_1x02_P5.00mm", 112, 146,
     {"1": "+12V_BUS", "2": "GND"}),
    ("J_MOTOR", "M+/M-", "TerminalBlock", "TerminalBlock_MaiXu_MX126-5.0-02P_1x02_P5.00mm", 112, 160,
     {"1": "M+", "2": "M-"}),
    # ---- MCU（右上）----
    ("J_F411", "STM32F411", "Connector_PinSocket_2.54mm", "PinSocket_2x20_P2.54mm_Vertical", 190, 108, F411),
    # ---- 驱动与电流检测（中）----
    ("J_BTS", "BTS7960", "Connector_PinSocket_2.54mm", "PinSocket_2x04_P2.54mm_Vertical", 152, 146, BTS),
    ("JP_EN", "EN-JMP", "Connector_PinHeader_2.54mm", "PinHeader_1x02_P2.54mm_Vertical", 162, 146,
     {"1": "+3V3", "2": "EN_BTS"}),               # 使能安全跳线
    ("R_RIS", "1k", "Resistor_SMD", "R_0805_2012Metric", 170, 146,
     {"1": "R_IS_RAW", "2": "R_IS_ADC"}),
    ("C_RIS", "100nF", "Capacitor_SMD", "C_0805_2012Metric", 176, 146,
     {"1": "R_IS_ADC", "2": "GND"}),
    ("R_LIS", "1k", "Resistor_SMD", "R_0805_2012Metric", 170, 152,
     {"1": "L_IS_RAW", "2": "L_IS_ADC"}),
    ("C_LIS", "100nF", "Capacitor_SMD", "C_0805_2012Metric", 176, 152,
     {"1": "L_IS_ADC", "2": "GND"}),
    # ---- 传感器连接器（下边一行）----
    ("J_ENC", "ENCODER", "Connector_PinSocket_2.54mm", "PinSocket_1x04_P2.54mm_Vertical", 128, 168,
     {"1": "+5V", "2": "GND", "3": "ENC_A", "4": "ENC_B"}),
    ("J_AS", "AS5600", "Connector_PinSocket_2.54mm", "PinSocket_1x04_P2.54mm_Vertical", 136, 168,
     {"1": "+3V3", "2": "GND", "3": "I2C_SCL", "4": "I2C_SDA"}),
    ("J_HX", "HX711", "Connector_PinSocket_2.54mm", "PinSocket_1x04_P2.54mm_Vertical", 144, 168,
     {"1": "+5V", "2": "GND", "3": "HX_DT", "4": "HX_SCK"}),
    ("J_DBG", "6ULL", "Connector_PinHeader_2.54mm", "PinHeader_1x04_P2.54mm_Vertical", 152, 168,
     {"1": "+5V", "2": "GND", "3": "UART_TX", "4": "UART_RX"}),
    ("J_FSR", "FSR", "Connector_PinHeader_2.54mm", "PinHeader_1x02_P2.54mm_Vertical", 160, 168,
     {"1": "+3V3", "2": "FSR_ADC"}),
    ("J_LOADCELL", "CELL", "TerminalBlock", "TerminalBlock_MaiXu_MX126-5.0-04P_1x04_P5.00mm", 182, 168,
     {"1": "LC_E+", "2": "LC_E-", "3": "LC_S+", "4": "LC_S-"}),
    # ---- 上拉/分压（最底一行）----
    ("R_ENC_A", "10k", "Resistor_SMD", "R_0805_2012Metric", 128, 180,
     {"1": "ENC_A", "2": "+3V3"}),
    ("R_ENC_B", "10k", "Resistor_SMD", "R_0805_2012Metric", 134, 180,
     {"1": "ENC_B", "2": "+3V3"}),
    ("R_I2C_SCL", "4.7k", "Resistor_SMD", "R_0805_2012Metric", 140, 180,
     {"1": "I2C_SCL", "2": "+3V3"}),
    ("R_I2C_SDA", "4.7k", "Resistor_SMD", "R_0805_2012Metric", 146, 180,
     {"1": "I2C_SDA", "2": "+3V3"}),
    ("R_FSR", "10k", "Resistor_SMD", "R_0805_2012Metric", 152, 180,
     {"1": "FSR_ADC", "2": "GND"}),
]

# 安装孔（四角 M3，单独放置以便铺铜避让）
MOUNTS = [
    ("H1", 103.5, 103.5), ("H2", 196.5, 103.5), ("H3", 196.5, 186.5), ("H4", 103.5, 186.5),
]

# 板框（100×90，≤100×100 内）
X0, Y0, W, H = 100.0, 100.0, 100.0, 90.0


def place(board, netinfo, ref, val, sub, name, x, y, padnets, hole_clr=None):
    fp = pcbnew.FootprintLoad(os.path.join(KICAD_FP, sub + ".pretty"), name)
    if fp is None:
        print("!! 无法加载封装", sub, name)
        return None
    fp.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(x), pcbnew.FromMM(y)))
    fp.SetOrientation(pcbnew.EDA_ANGLE(0.0))
    fp.SetReference(ref)
    fp.SetValue(val)
    for pad in fp.Pads():
        nn = padnets.get(pad.GetPadName())
        if nn and nn in netinfo:
            pad.SetNet(netinfo[nn])
        if hole_clr is not None:
            pad.SetLocalClearance(pcbnew.FromMM(hole_clr))
    board.Add(fp)
    return fp


# net class 规格：(类名, 成员网络, 线宽 mm, 间距 mm)
NC_SPECS = [
    ("POWER", ["+12V_RAW", "+12V_SW", "+12V_BUS"], 3.0, 0.30),
    ("MOTOR", ["M+", "M-"], 3.0, 0.30),
    ("PWR5V", ["+5V", "SW_NODE"], 1.0, 0.25),
    ("PWR3V3", ["+3V3"], 0.5, 0.25),
    ("GNDN", ["GND"], 0.5, 0.25),
]


def apply_netclasses():
    """后处理：.kicad_pro 写入规则，.kicad_pcb 插入 net_class 块（KiCad 10 API 不便，直接改文本）。"""
    import json
    pro_path = OUT.replace(".kicad_pcb", ".kicad_pro")
    # --- .kicad_pro ---
    with open(pro_path, encoding="utf-8") as f:
        pro = json.load(f)
    classes = pro.setdefault("net_settings", {}).setdefault("classes", [])
    custom = {s[0] for s in NC_SPECS} | {"Default"}
    classes[:] = [c for c in classes if c["name"] not in custom]
    classes.append({
        "bus_width": 12, "clearance": 0.2, "diff_pair_gap": 0.25,
        "diff_pair_via_gap": 0.25, "diff_pair_width": 0.2, "line_style": 0,
        "microvia_diameter": 0.3, "microvia_drill": 0.1, "name": "Default",
        "pcb_color": "rgba(0, 0, 0, 0.000)", "priority": 2147483647,
        "schematic_color": "rgba(0, 0, 0, 0.000)", "track_width": 0.25,
        "tuning_profile": "", "via_diameter": 0.8, "via_drill": 0.4, "wire_width": 6,
    })
    for name, members, w, clr in NC_SPECS:
        classes.append({
            "bus_width": 12, "clearance": clr, "diff_pair_gap": 0.25,
            "diff_pair_via_gap": 0.25, "diff_pair_width": 0.2, "line_style": 0,
            "members": members,
            "microvia_diameter": 0.3, "microvia_drill": 0.1, "name": name,
            "pcb_color": "rgba(0, 0, 0, 0.000)", "priority": 2147483646,
            "schematic_color": "rgba(0, 0, 0, 0.000)", "track_width": w,
            "tuning_profile": "", "via_diameter": 0.8, "via_drill": 0.4, "wire_width": 6,
        })
    ds = pro.setdefault("board", {}).setdefault("design_settings", {})
    ds["track_widths"] = [0.25, 0.5, 1.0, 2.0, 3.0]
    ds.setdefault("rules", {}).update({"min_clearance": 0.2})
    with open(pro_path, "w", encoding="utf-8") as f:
        json.dump(pro, f, indent=2, ensure_ascii=False)
    print("net class 已写入 .kicad_pro（KiCad 10 不再在 .kicad_pcb 存 net_class）")


def main():
    board = pcbnew.NewBoard(OUT)

    netinfo = {}
    for n in NETS:
        ni = pcbnew.NETINFO_ITEM(board, n)
        board.Add(ni)
        netinfo[n] = ni

    # 板框 Edge.Cuts
    corners = [(X0, Y0), (X0 + W, Y0), (X0 + W, Y0 + H), (X0, Y0 + H)]
    for i in range(4):
        a, b = corners[i], corners[(i + 1) % 4]
        seg = pcbnew.PCB_SHAPE(board, pcbnew.SHAPE_T_SEGMENT)
        seg.SetStart(pcbnew.VECTOR2I(pcbnew.FromMM(a[0]), pcbnew.FromMM(a[1])))
        seg.SetEnd(pcbnew.VECTOR2I(pcbnew.FromMM(b[0]), pcbnew.FromMM(b[1])))
        seg.SetLayer(pcbnew.Edge_Cuts)
        board.Add(seg)

    # 元件
    for (ref, val, sub, name, x, y, padnets) in PARTS:
        place(board, netinfo, ref, val, sub, name, x, y, padnets)

    # 安装孔（pad 设 1.0mm 局部间距，铺铜填充自动避让）
    for (ref, x, y) in MOUNTS:
        place(board, netinfo, ref, "M3", "MountingHole", "MountingHole_3.2mm_M3", x, y, {}, hole_clr=1.0)

    # GND 铺铜（底层）
    zone = pcbnew.ZONE(board)
    poly = pcbnew.SHAPE_POLY_SET()
    poly.NewOutline()
    ins = 1.5
    poly.Append(pcbnew.FromMM(X0 + ins), pcbnew.FromMM(Y0 + ins))
    poly.Append(pcbnew.FromMM(X0 + W - ins), pcbnew.FromMM(Y0 + ins))
    poly.Append(pcbnew.FromMM(X0 + W - ins), pcbnew.FromMM(Y0 + H - ins))
    poly.Append(pcbnew.FromMM(X0 + ins), pcbnew.FromMM(Y0 + H - ins))
    zone.SetOutline(poly)
    zone.SetLayer(pcbnew.B_Cu)
    zone.SetNet(netinfo["GND"])
    board.Add(zone)

    board.BuildConnectivity()
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    pcbnew.SaveBoard(OUT, board)
    apply_netclasses()
    print("生成完成：", OUT)
    print("元件数", len(PARTS) + len(MOUNTS), "网络数", len(NETS))


if __name__ == "__main__":
    main()
