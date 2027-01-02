"""同步到板验收页内嵌的 Rev B 焊盘、器件和走线数据。"""

import argparse
import json
import math
import re
from pathlib import Path

from generate_assembly_guide import (
    BOM_PATH, NETLIST_PATH, PCB_PATH, parse_footprints, read_csv,
)

PAGE = Path(__file__).resolve().parents[2] / "docs/hardware/board_bringup.html"


def board_data() -> dict:
    """返回元件面坐标（mm，向下为正）及两层走线。"""
    footprints = parse_footprints(PCB_PATH)
    bom = {r["Ref"]: r for r in read_csv(BOM_PATH)}
    nets = {(r["reference"], r["pad"]): r for r in read_csv(NETLIST_PATH)}
    parts = {}
    for ref in sorted({key[0] for key in nets}):
        fp = footprints[ref]
        item = bom.get(ref, {})
        rotation = math.radians(-fp["rot"])
        cos, sin = math.cos(rotation), math.sin(rotation)
        pads = []
        for pad in fp["pads"]:
            number = pad["number"]
            entry = nets.pop((ref, number))
            x, y = pad["x"], pad["y"]
            width, height = pad["width"], pad["height"]
            if fp["rot"] % 180:
                width, height = height, width
            pads.append(dict(
                n=number, net=entry["net"], fn=entry["function"],
                x=round(fp["x"] + x*cos - y*sin, 5),
                y=round(fp["y"] + x*sin + y*cos, 5),
                w=width, h=height, shape=pad["shape"],
                hole=pad["pad_type"] == "thru_hole",
            ))
        parts[ref] = dict(
            value=item.get("Value", pads[0]["net"]), mpn=item.get("MPN", ""),
            pkg=item.get("Package", "测试孔"), dnp=item.get("Assembly") == "DNP",
            pads=pads,
        )
    tracks = []
    for start, end, width, layer, net in re.findall(
        r'\(segment\s+\(start ([^)]+)\)\s+\(end ([^)]+)\)\s+\(width ([^)]+)\)'
        r'\s+\(layer "(.)\.Cu"\)\s+\(net "([^"]+)"', PCB_PATH.read_text("utf-8")
    ):
        tracks.append([net, layer, float(width), *map(float, (start+" "+end).split())])
    if nets or len(parts) != 53 or len(tracks) != 246:
        raise ValueError("Rev B 数据发生变化，请重新核对验收项目与实物版本")
    return dict(parts=parts, tracks=tracks)


def main() -> None:
    """默认只校验，加 --write 后仅更新页面内的数据区。"""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    source = PAGE.read_text(encoding="utf-8")
    start = '<script type="application/json" id="pcb_data">'
    before, rest = source.split(start)
    current, after = rest.split("</script>", 1)
    data = json.dumps(board_data(), ensure_ascii=False, separators=(",", ":"))
    data = data.replace("<", r"\u003c")
    if args.write:
        PAGE.write_text(before + start + data + "</script>" + after, encoding="utf-8")
    elif current != data:
        raise SystemExit("验收页板图数据未同步")
    print("Rev B: 53 references, 169 pads, 246 segments.")


if __name__ == "__main__":
    main()
