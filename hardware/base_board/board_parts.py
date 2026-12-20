"""Shared electrical design and component selection for D22 rev B."""
from dataclasses import dataclass
from pathlib import Path
import os
import uuid

ROOT = Path(__file__).resolve().parent
SHARE = Path(os.getenv("KICAD_SHARE", r"D:\KiCad\share\kicad"))
SHEET = "385bcbc7-e014-4159-9ab5-4993e494ebd8"


def uid(key):
    return str(uuid.uuid5(uuid.UUID(SHEET), key))


# LCSC package lookup, 2026-12-20. Orderable variants matter for diode cases.
CATALOG = {
    "C381115": ("DC-005-5A-2.5", "插件", "https://item.szlcsc.com/353347.html?asst=lcsc_agent"),
    "C5183929": ("MKDS 1,5/ 2-5,08", "插件,P=5.08mm", "https://item.szlcsc.com/5848879.html?asst=lcsc_agent"),
    "C2905423": ("KH-2.54FH-1X20P-H8.5", "插件,P=2.54mm", "https://item.szlcsc.com/3175197.html?asst=lcsc_agent"),
    "C2905415": ("KH-2.54FH-1X4P-H8.5", "插件,P=2.54mm", "https://item.szlcsc.com/3175189.html?asst=lcsc_agent"),
    "C92271": ("DS1023-2*4SF11", "插件,P=2.54mm", "https://item.szlcsc.com/93464.html?asst=lcsc_agent"),
    "C32713268": ("HX PZ2.54-1x2P ZZ", "插件,P=2.54mm", "https://item.szlcsc.com/34444548.html?asst=lcsc_agent"),
    "C32713270": ("HX PZ2.54-1x4P ZZ", "插件,P=2.54mm", "https://item.szlcsc.com/34444550.html?asst=lcsc_agent"),
    "C32713271": ("HX PZ2.54-1x5P ZZ", "插件,P=2.54mm", "https://item.szlcsc.com/34444551.html?asst=lcsc_agent"),
    "C48985875": ("1812L300/30GR", "1812", "https://item.szlcsc.com/51318599.html?asst=lcsc_agent"),
    "C7420369": ("SS54", "SMA(DO-214AC)", "https://item.szlcsc.com/8397191.html?asst=lcsc_agent"),
    "C48642440": ("B340A", "SMA", "https://item.szlcsc.com/50921404.html?asst=lcsc_agent"),
    "C15051": ("MP1584EN-LF-Z", "SOIC-8-EP", "https://item.szlcsc.com/15724.html?asst=lcsc_agent"),
    "C128693": ("SMMS0630-150M", "SMD,7.3x6.6mm", "https://item.szlcsc.com/139978.html?asst=lcsc_agent"),
    "C138687": ("CL32B106KBJNNNE", "1210", "https://item.szlcsc.com/150006.html?asst=lcsc_agent"),
    "C55530": ("CL32B226KOJNNNE", "1210", "https://item.szlcsc.com/56557.html?asst=lcsc_agent"),
    "C5137467": ("FCC0805B104K500DT", "0805", "https://item.szlcsc.com/5746969.html?asst=lcsc_agent"),
    "C107111": ("CC0805JRNPO9BN151", "0805", "https://item.szlcsc.com/108327.html?asst=lcsc_agent"),
    "C2930185": ("FRC0805F2492TS", "0805", "https://item.szlcsc.com/3267118.html?asst=lcsc_agent"),
    "C17547": ("0805W8F2103T5E", "0805", "https://item.szlcsc.com/18235.html?asst=lcsc_agent"),
    "C17414": ("0805W8F1002T5E", "0805", "https://item.szlcsc.com/18102.html?asst=lcsc_agent"),
    "C149504": ("0805W8F1003T5E", "0805", "https://item.szlcsc.com/160838.html?asst=lcsc_agent"),
    "C2933438": ("FRC0805F4022TS", "0805", "https://item.szlcsc.com/3279540.html?asst=lcsc_agent"),
    "C17513": ("0805W8F1001T5E", "0805", "https://item.szlcsc.com/18201.html?asst=lcsc_agent"),
    "C17673": ("0805W8F4701T5E", "0805", "https://item.szlcsc.com/18361.html?asst=lcsc_agent"),
    "": ("", "", ""),
}

FP = {
    "JACK": "base_board_local:DC-005-5A-2.5",
    "TB": "TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1,5-2-5.08_1x02_P5.08mm_Horizontal",
    "PPTC": "Fuse:Fuse_1812_4532Metric",
    "D": "Diode_SMD:D_SMA",
    "U": "base_board_local:MP1584EN_SOIC8E",
    "L": "base_board_local:SMMS0630",
    "R": "Resistor_SMD:R_0805_2012Metric",
    "C": "Capacitor_SMD:C_0805_2012Metric",
    "BULK": "Capacitor_SMD:C_1210_3225Metric",
    "TP": "TestPoint:TestPoint_Plated_Hole_D2.0mm",
    "H": "MountingHole:MountingHole_3.2mm_M3",
}
for key, style, count in (("F", "Socket", "1x20"), ("SWD", "Socket", "1x04"),
                          ("BTS", "Socket", "2x04"), ("P2", "Header", "1x02"),
                          ("P4", "Header", "1x04"), ("P5", "Header", "1x05")):
    FP[key] = f"Connector_Pin{style}_2.54mm:Pin{style}_{count}_P2.54mm_Vertical"


@dataclass
class Part:
    kind: str
    value: str
    code: str
    x: float
    y: float
    nets: list
    angle: int
    role: str
    dnp: bool

    @property
    def footprint(self):
        return FP[self.kind]


parts = {}


def add(ref, kind, value, code, x, y, nets, angle=0, role="", dnp=False):
    assert ref not in parts and code in CATALOG
    parts[ref] = Part(kind, value, code, x, y, nets.split(), angle, role or value, dnp)


# Pin lists are always in physical pad number order. Dash means explicit NC.
def terminal(ref, name, x, nets):
    add(ref, "TB", name, "C5183929", x, 73.8, nets)


add("J1", "JACK", "DC-005", "C381115", 86.7, 60, "+12V_RAW GND -", 180)
add("F1", "PPTC", "3A hold", "C48985875", 82, 63, "+12V_RAW FUSED", -90)
terminal("J2", "KCD1 loop", 78, "+12V_SW FUSED")
terminal("J3", "IBT B", 64, "+12V_BUS GND")
terminal("J4", "IBT M", 48, "M+ M-")
terminal("J5", "Motor", 34, "M+ M-")
add("D1", "D", "SS54", "C7420369", 71, 64, "+12V_BUS +12V_SW", role="D_PROT")
add("U1", "U", "MP1584EN", "C15051", 69, 42,
    "SW_NODE BUCK_EN COMP FB GND FREQ +12V_BUS BST GND")
add("D2", "D", "B340A", "C48642440", 64, 34.7, "SW_NODE GND", 90, "D_SW")
add("L1", "L", "15uH", "C128693", 56.5, 36.8, "SW_NODE +5V", 180)
add("C1", "BULK", "10u/50V", "C138687", 79, 39.875, "+12V_BUS GND", 90, "C_IN1")
add("C2", "C", "100n/50V", "C5137467", 74.6, 40.415, "+12V_BUS GND", 90, "C_IN2")
add("C3", "C", "100n/50V", "C5137467", 69, 36.9, "BST SW_NODE", 180, "C_BST")
add("C4", "BULK", "22u/16V", "C55530", 54.1, 44, "+5V GND", 0, "C_OUT1")
add("C5", "C", "100n/50V", "C5137467", 54.25, 47.5, "+5V GND", 0, "C_OUT2")
add("C6", "C", "150p", "C107111", 62, 45, "COMP COMP_RC", 180, "C_COMP")
add("C7", "C", "DNP", "", 62, 50.8, "COMP GND", 180, "HF trim", True)


def resistor(n, value, role, x, y, nets, angle=0, dnp=False):
    code = {"100k": "C149504", "24.9k": "C2930185", "210k": "C17547",
            "40.2k": "C2933438", "10k": "C17414", "1k": "C17513", "4.7k": "C17673"}
    add(f"R{n}", "R", value, code[value], x, y, nets, angle, role, dnp)


resistor(1, "210k", "R_FB1", 65.8, 48, "+5V FB")
resistor(2, "40.2k", "R_FB2", 70, 48, "FB GND")
resistor(3, "100k", "R_COMP", 59, 47.9, "COMP_RC GND", -90)
resistor(4, "100k", "R_FREQ", 75, 44.4, "FREQ GND")
resistor(5, "100k", "EN high", 62.4, 42, "+12V_BUS BUCK_EN")
resistor(6, "24.9k", "EN low", 58.8, 42, "GND BUCK_EN")

# WeAct V3.1 viewed from top, USB pointing north. Both strips start at USB.
LEFT = "PB12 PB13 PB14 PB15 PA8 PA9 PA10 PA11 PA12 PA15 PB3 PB4 PB5 PB6 PB7 PB8 PB9 5V GND 3V3"
RIGHT = "5V GND 3V3 PB10 PB2 PB1 PB0 PA7 PA6 PA5 PA4 PA3 PA2 PA1 PA0 NRST PC15 PC14 PC13 VBAT"
add("J6", "F", "F411 west", "C2905423", 30, 3,
    "HX2_SCK HX2_DT - - RPWM LPWM - - - - - - - - - I2C_SCL I2C_SDA CORE_5V GND +3V3")
add("J7", "F", "F411 east", "C2905423", 45.24, 3,
    "CORE_5V GND +3V3 - - HX1_DT HX1_SCK ENC_B ENC_A R_IS_ADC FSR_ADC UART_RX UART_TX L_IS_ADC - - - - - -")
add("J8", "SWD", "Core SWD", "C2905415", 33.81, 47.45, "+3V3 SWDIO SWCLK GND", 90)
add("J9", "P4", "SWD", "C32713270", 33.81, 57.5, "+3V3 GND SWDIO SWCLK", 90)
add("J10", "BTS", "IBT-2", "C92271", 9, 20, "+5V GND R_IS L_IS R_EN L_EN RPWM LPWM", 90)
add("J11", "P5", "HX711 E5", "C32713271", 56, 5, "+5V +3V3 GND HX1_DT HX1_SCK")
add("J12", "P5", "HX711 E6", "C32713271", 9, 5, "+5V +3V3 GND HX2_DT HX2_SCK")
add("J13", "P4", "Encoder", "C32713270", 75, 6, "+3V3 GND ENC_A ENC_B")
add("J14", "P4", "AS5600", "C32713270", 9, 41, "+3V3 GND I2C_SCL I2C_SDA")
add("J15", "P4", "UART", "C32713270", 90, 19, "+3V3 GND UART_TX UART_RX")
add("J16", "P2", "FSR opt", "C32713268", 70, 24, "+3V3 FSR_ADC", dnp=True)
for i, x, signal in [(17, 10, "R_EN"), (18, 18, "L_EN"), (19, 20, "CORE_5V")]:
    supply = "+5V" if i == 19 else "+3V3"
    add(f"JP{i}", "P2", signal, "C32713268", x, 32 if i != 19 else 56, f"{supply} {signal}")
resistor(7, "4.7k", "R_SCL", 20, 44, "+3V3 I2C_SCL")
resistor(8, "4.7k", "R_SDA", 20, 48, "+3V3 I2C_SDA")
resistor(9, "10k", "R_ENC_A", 66, 12, "+3V3 ENC_A")
resistor(10, "10k", "R_ENC_B", 66, 16, "+3V3 ENC_B")
resistor(11, "1k", "R_RIS", 39.7, 24, "R_IS R_IS_ADC")
resistor(12, "1k", "R_LIS", 39.7, 34, "L_IS L_IS_ADC")
resistor(13, "10k", "R_FSR", 59, 26, "FSR_ADC GND", dnp=True)
for n, sig, y in [(8, "R_IS_ADC", 27), (9, "L_IS_ADC", 37)]:
    add(f"C{n}", "C", "100n/50V", "C5137467", 39.7, y, sig + " GND", 180, sig + " RC")
for i, sig in enumerate(("RPWM", "LPWM", "R_EN", "L_EN")):
    resistor(14+i, "10k", sig+" idle", 23, 18+i*4, sig+" GND")
for i, (sig, x, y) in enumerate([("+12V_BUS", 82, 50), ("+5V", 53.3, 52), ("GND", 76, 52)], 1):
    add(f"TP{i}", "TP", sig, "", x, y, sig)
for i, (x, y) in enumerate([(3, 3), (97, 3), (3, 77), (97, 77)], 1):
    add(f"H{i}", "H", "M3", "", x, y, "")

NET = {n: i for i, n in enumerate(dict.fromkeys(n for p in parts.values() for n in p.nets if n != "-"), 1)}



