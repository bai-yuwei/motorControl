from __future__ import annotations

import base64
import csv
import html
import json
import math
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parent
POS_PATH = ROOT / "fabrication" / "base_board_pos.csv"
BOM_PATH = ROOT / "fabrication" / "base_board_bom.csv"
NETLIST_PATH = ROOT / "netlist.csv"
PCB_PATH = ROOT / "base_board.kicad_pcb"
IMAGE_PATH = ROOT / "base_board_3d.png"
OUTPUT_PATH = ROOT / "assembly_guide.html"


def read_csv(path: Path) -> list[dict[str, str]]:
    """读取 UTF-8 CSV，返回字典行。"""
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def extract_footprint_blocks(text: str) -> list[str]:
    """按括号层级提取 KiCad PCB 中的 footprint 块。"""
    blocks: list[str] = []
    for match in re.finditer(r"\(footprint\s+\"", text):
        start = match.start()
        depth = 0
        end = start
        for index in range(start, len(text)):
            char = text[index]
            if char == "(":
                depth += 1
            elif char == ")":
                depth -= 1
                if depth == 0:
                    end = index + 1
                    break
        blocks.append(text[start:end])
    return blocks


def parse_footprints(path: Path) -> dict[str, dict]:
    """提取位号、封装原点、旋转角和焊盘局部坐标。"""
    text = path.read_text(encoding="utf-8")
    footprints: dict[str, dict] = {}
    for block in extract_footprint_blocks(text):
        placement = re.search(
            r"\n\s*\(at\s+([-\d.]+)\s+([-\d.]+)(?:\s+([-\d.]+))?\)",
            block,
        )
        reference = re.search(r'\(property\s+"Reference"\s+"([^"]+)"', block)
        if not placement or not reference:
            continue
        pads = []
        pad_pattern = re.compile(
            r'\(pad\s+"([^"]+)"\s+(\S+)\s+(\S+)'
            r'.*?\(at\s+([-\d.]+)\s+([-\d.]+)(?:\s+[-\d.]+)?\)'
            r'.*?\(size\s+([-\d.]+)\s+([-\d.]+)\)',
            re.S,
        )
        for pad in pad_pattern.finditer(block):
            pads.append(
                {
                    "number": pad.group(1),
                    "pad_type": pad.group(2),
                    "shape": pad.group(3),
                    "x": float(pad.group(4)),
                    "y": float(pad.group(5)),
                    "width": float(pad.group(6)),
                    "height": float(pad.group(7)),
                }
            )
        footprints[reference.group(1)] = {
            "footprint": re.match(r'\(footprint\s+"([^"]+)"', block).group(1),
            "x": float(placement.group(1)),
            "y": float(placement.group(2)),
            "rot": float(placement.group(3) or 0),
            "pads": pads,
        }
    return footprints


def category_for(reference: str) -> str:
    """把位号归入页面筛选类别。"""
    if reference.startswith(("J", "JP")):
        return "接口"
    if reference.startswith("R"):
        return "电阻"
    if reference.startswith("C"):
        return "电容"
    if reference.startswith("D"):
        return "二极管"
    if reference.startswith("U"):
        return "芯片"
    if reference.startswith("L"):
        return "电感"
    if reference.startswith("F"):
        return "保险丝"
    return "其他"


def body_size(package: str, pads: list[dict]) -> tuple[float, float]:
    """按常见封装给出丝印主体尺寸，连接器优先使用焊盘范围。"""
    package_lower = package.lower()
    fixed_sizes = (
        ("0805", (2.0, 1.25)),
        ("1210", (3.2, 2.5)),
        ("d_sma", (5.6, 2.7)),
        ("1812", (4.5, 3.2)),
        ("mp1584", (6.0, 5.4)),
        ("smms", (7.3, 6.6)),
        ("dc-005", (10.0, 8.0)),
        ("terminalblock", (10.2, 7.0)),
    )
    for token, size in fixed_sizes:
        if token in package_lower:
            return size
    if not pads:
        return (4.0, 4.0)
    max_x = max(abs(pad["x"]) + pad["width"] / 2 for pad in pads)
    max_y = max(abs(pad["y"]) + pad["height"] / 2 for pad in pads)
    min_x = min(pad["x"] - pad["width"] / 2 for pad in pads)
    min_y = min(pad["y"] - pad["height"] / 2 for pad in pads)
    return (max(2.6, max_x - min_x + 1.4), max(2.6, max_y - min_y + 1.4))


def make_component_rows() -> list[dict]:
    """合并实装坐标、BOM、网表和 KiCad 焊盘信息。"""
    pos_rows = read_csv(POS_PATH)
    bom_rows = {row["Ref"]: row for row in read_csv(BOM_PATH)}
    net_rows = read_csv(NETLIST_PATH)
    nets: dict[str, list[str]] = {}
    for row in net_rows:
        net = row["net"]
        if net not in ("", "-"):
            nets.setdefault(row["reference"], [])
            if net not in nets[row["reference"]]:
                nets[row["reference"]].append(net)
    footprints = parse_footprints(PCB_PATH)
    components: list[dict] = []
    for row in pos_rows:
        reference = row["Ref"]
        bom = bom_rows.get(reference, {})
        fp = footprints.get(reference, {"footprint": row["Package"], "pads": []})
        pads = fp["pads"]
        components.append(
            {
                "reference": reference,
                "value": row["Val"],
                "function": bom.get("Function", row["Val"]),
                "category": category_for(reference),
                "package": bom.get("Package", row["Package"]),
                "footprint": row["Package"],
                "x": float(row["PosX"]),
                "y": -float(row["PosY"]),
                "rot": float(row["Rot"]),
                "side": row["Side"],
                "lcsc": bom.get("LCSC", ""),
                "mpn": bom.get("MPN", ""),
                "url": bom.get("URL", ""),
                "nets": nets.get(reference, []),
                "pads": pads,
                "body_width": body_size(row["Package"], pads)[0],
                "body_height": body_size(row["Package"], pads)[1],
            }
        )
    return components


def svg_component(component: dict) -> str:
    """生成单个可交互元件的 SVG。"""
    reference = html.escape(component["reference"])
    value = html.escape(component["value"])
    category = html.escape(component["category"])
    package = html.escape(component["footprint"])
    body_width = component["body_width"]
    body_height = component["body_height"]
    hit_width = max(body_width + 2.0, 4.0)
    hit_height = max(body_height + 2.0, 4.0)
    parts = [
        f'<g class="component component-{reference}" tabindex="0" '
        f'data-reference="{reference}" data-category="{category}" '
        f'aria-label="{reference} {value}" transform="translate({component["x"]:.4f} {component["y"]:.4f}) rotate({component["rot"]:.4f})">',
        f'<title>{reference} · {value} · {package}</title>',
        f'<rect class="component_hitbox" x="{-hit_width / 2:.3f}" y="{-hit_height / 2:.3f}" '
        f'width="{hit_width:.3f}" height="{hit_height:.3f}" rx="0.8"/>',
        f'<rect class="component_body" x="{-body_width / 2:.3f}" y="{-body_height / 2:.3f}" '
        f'width="{body_width:.3f}" height="{body_height:.3f}" rx="0.7"/>',
    ]
    for pad in component["pads"]:
        pad_class = "pad_through" if pad["pad_type"] == "thru_hole" else "pad_smd"
        if pad["pad_type"] == "thru_hole":
            radius = min(pad["width"], pad["height"]) / 2
            parts.append(
                f'<circle class="component_pad {pad_class}" cx="{pad["x"]:.4f}" cy="{pad["y"]:.4f}" '
                f'r="{radius:.4f}" data-pad="{html.escape(pad["number"])}"/>'
            )
        else:
            parts.append(
                f'<rect class="component_pad {pad_class}" x="{pad["x"] - pad["width"] / 2:.4f}" '
                f'y="{pad["y"] - pad["height"] / 2:.4f}" width="{pad["width"]:.4f}" '
                f'height="{pad["height"]:.4f}" rx="0.25" data-pad="{html.escape(pad["number"])}"/>'
            )
    parts.extend(
        [
            '<circle class="pin_one" cx="0" cy="0" r="0.35"/>',
            f'<text class="reference_label" x="0" y="{-body_height / 2 - 0.65:.3f}">{reference}</text>',
            "</g>",
        ]
    )
    return "".join(parts)


def make_html(components: list[dict]) -> str:
    """生成可离线打开的交互式装配对照图。"""
    image_data = base64.b64encode(IMAGE_PATH.read_bytes()).decode("ascii")
    data_json = json.dumps(components, ensure_ascii=False, separators=(",", ":"))
    svg_components = "\n".join(svg_component(component) for component in components)
    categories = sorted({component["category"] for component in components})
    category_options = "".join(
        f'<option value="{html.escape(category)}">{html.escape(category)}</option>'
        for category in categories
    )
    table_rows = "\n".join(
        f'<tr data-reference="{html.escape(component["reference"])}" data-category="{html.escape(component["category"])}" tabindex="0">'
        f'<td class="table_ref">{html.escape(component["reference"])}</td>'
        f'<td>{html.escape(component["value"])}</td>'
        f'<td>{html.escape(component["category"])}</td>'
        f'<td>{component["x"]:.2f}, {component["y"]:.2f}</td></tr>'
        for component in components
    )
    return f'''<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>D22 Rev B · 焊接对照图</title>
<style>
:root {{
  color-scheme: dark;
  --ink: #e9f1ee;
  --muted: #8fa8a0;
  --panel: #10201f;
  --panel_alt: #142928;
  --line: #27433e;
  --board: #2d6b5b;
  --board_edge: #81c6a5;
  --copper: #e7a65d;
  --cyan: #7edfd2;
  --pink: #f7a6ad;
  --yellow: #ffe49a;
}}
* {{ box-sizing: border-box; }}
body {{ margin: 0; min-height: 100vh; background: #091413; color: var(--ink); font-family: "Segoe UI", "Noto Sans SC", Arial, sans-serif; }}
button, input, select {{ font: inherit; }}
.app_shell {{ width: min(1500px, 100%); margin: 0 auto; padding: 24px 24px 36px; }}
.topbar {{ display: flex; align-items: flex-end; justify-content: space-between; gap: 20px; margin-bottom: 20px; }}
.kicker {{ color: var(--copper); font-size: 12px; letter-spacing: .16em; text-transform: uppercase; }}
h1 {{ margin: 7px 0 0; font-size: clamp(25px, 3vw, 42px); line-height: 1; letter-spacing: -.04em; font-weight: 700; }}
.subtitle {{ margin: 10px 0 0; color: var(--muted); font-size: 14px; }}
.top_stats {{ display: flex; gap: 10px; flex-wrap: wrap; justify-content: flex-end; }}
.stat {{ border-left: 2px solid var(--line); padding: 2px 0 2px 12px; min-width: 92px; }}
.stat strong {{ display: block; color: var(--cyan); font-size: 22px; line-height: 1; }}
.stat span {{ color: var(--muted); font-size: 12px; }}
.workspace {{ display: grid; grid-template-columns: minmax(0, 1fr) 360px; gap: 18px; align-items: start; }}
.board_panel, .side_panel {{ background: var(--panel); border: 1px solid var(--line); box-shadow: 0 18px 50px rgba(0,0,0,.22); }}
.board_panel {{ padding: 16px; min-width: 0; }}
.panel_head {{ display: flex; align-items: center; justify-content: space-between; gap: 12px; margin-bottom: 12px; }}
.panel_head h2 {{ margin: 0; font-size: 15px; letter-spacing: .03em; }}
.mode_note {{ color: var(--muted); font-size: 12px; }}
.board_stage {{ position: relative; overflow: hidden; background: #0b1918; border: 1px solid #1b3431; padding: 18px; }}
.board_stage::before {{ content: ""; position: absolute; inset: 0; background: radial-gradient(circle at 20% 20%, rgba(126,223,210,.08), transparent 34%), linear-gradient(90deg, rgba(255,255,255,.022) 1px, transparent 1px), linear-gradient(rgba(255,255,255,.022) 1px, transparent 1px); background-size: auto, 24px 24px, 24px 24px; pointer-events: none; }}
.board_svg {{ display: block; position: relative; width: 100%; height: auto; max-height: 75vh; }}
.board_outline {{ fill: var(--board); stroke: var(--board_edge); stroke-width: .45; filter: drop-shadow(0 12px 15px rgba(0,0,0,.35)); }}
.grid_line {{ stroke: rgba(205,244,222,.16); stroke-width: .12; }}
.grid_label {{ fill: rgba(205,244,222,.52); font-size: 1.5px; font-family: ui-monospace, Consolas, monospace; }}
.board_mark {{ fill: none; stroke: rgba(231,166,93,.7); stroke-width: .22; }}
.mount_hole {{ fill: #0b1918; stroke: #b4ead4; stroke-width: .25; }}
.mount_inner {{ fill: #091413; stroke: #6f9c89; stroke-width: .16; }}
.component {{ cursor: pointer; outline: none; }}
.component_hitbox {{ fill: transparent; stroke: transparent; }}
.component_body {{ fill: rgba(16, 32, 31, .82); stroke: rgba(220,255,235,.70); stroke-width: .18; }}
.component_pad {{ fill: #d6b16f; stroke: #6a4b22; stroke-width: .12; }}
.pad_smd {{ fill: #d5a95f; }}
.pad_through {{ fill: #d2a35a; }}
.pin_one {{ fill: var(--pink); opacity: .9; }}
.reference_label {{ fill: rgba(244,255,248,.95); font-size: 1.45px; text-anchor: middle; font-weight: 700; paint-order: stroke; stroke: rgba(9,20,19,.7); stroke-width: .25px; pointer-events: none; }}
.component:hover .component_body, .component:focus .component_body, .component.is_active .component_body {{ fill: #0e3030; stroke: var(--yellow); stroke-width: .42; }}
.component:hover .component_pad, .component:focus .component_pad, .component.is_active .component_pad {{ fill: var(--yellow); stroke: #fff5c9; stroke-width: .18; }}
.component:hover .reference_label, .component:focus .reference_label, .component.is_active .reference_label {{ fill: #fff3b1; font-size: 1.75px; }}
.legend {{ display: flex; flex-wrap: wrap; gap: 10px 18px; color: var(--muted); font-size: 12px; margin-top: 12px; }}
.legend_item {{ display: inline-flex; align-items: center; gap: 6px; }}
.swatch {{ width: 11px; height: 11px; border: 1px solid var(--line); }}
.swatch_body {{ background: rgba(16, 32, 31, .82); border-color: rgba(220,255,235,.7); }}
.swatch_pad {{ background: #d5a95f; }}
.swatch_hover {{ background: var(--yellow); }}
.side_panel {{ display: grid; gap: 0; overflow: hidden; }}
.side_section {{ padding: 16px; border-bottom: 1px solid var(--line); }}
.side_section:last-child {{ border-bottom: 0; }}
.side_section h2 {{ margin: 0 0 11px; font-size: 14px; }}
.controls {{ display: grid; gap: 9px; }}
.control_label {{ color: var(--muted); font-size: 12px; }}
input, select {{ width: 100%; border: 1px solid #2d5149; background: #0b1918; color: var(--ink); padding: 9px 10px; border-radius: 0; outline: none; }}
input:focus, select:focus {{ border-color: var(--cyan); box-shadow: 0 0 0 2px rgba(126,223,210,.12); }}
.detail_empty {{ color: var(--muted); font-size: 13px; line-height: 1.6; }}
.detail_card {{ display: none; }}
.detail_card.visible {{ display: block; }}
.detail_ref {{ display: flex; justify-content: space-between; align-items: baseline; gap: 10px; }}
.detail_ref strong {{ color: var(--cyan); font-size: 25px; letter-spacing: -.04em; }}
.detail_ref span {{ color: var(--copper); font-size: 12px; }}
.detail_value {{ margin: 4px 0 14px; font-size: 18px; }}
.detail_grid {{ display: grid; grid-template-columns: 84px 1fr; gap: 7px 10px; margin: 0; font-size: 12px; }}
.detail_grid dt {{ color: var(--muted); }}
.detail_grid dd {{ margin: 0; overflow-wrap: anywhere; }}
.net_list {{ display: flex; gap: 5px; flex-wrap: wrap; }}
.net_chip {{ border: 1px solid #35675d; padding: 3px 6px; color: #b8eee1; font-family: ui-monospace, Consolas, monospace; font-size: 11px; }}
.detail_link {{ color: var(--cyan); }}
.table_wrap {{ max-height: 260px; overflow: auto; border: 1px solid var(--line); }}
table {{ width: 100%; border-collapse: collapse; font-size: 12px; }}
th, td {{ padding: 8px 7px; border-bottom: 1px solid rgba(39,67,62,.72); text-align: left; white-space: nowrap; }}
th {{ position: sticky; top: 0; background: #142928; color: var(--muted); font-weight: 500; }}
tbody tr {{ cursor: pointer; }}
tbody tr:hover, tbody tr:focus, tbody tr.is_active {{ background: rgba(126,223,210,.10); outline: none; }}
.table_ref {{ color: var(--cyan); font-weight: 700; }}
.note {{ color: var(--muted); font-size: 12px; line-height: 1.6; }}
.note strong {{ color: var(--ink); font-weight: 600; }}
.reference_image {{ width: 100%; display: block; opacity: .86; margin-top: 10px; border: 1px solid #2d5149; }}
@media (max-width: 1050px) {{ .workspace {{ grid-template-columns: 1fr; }} .side_panel {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }} .side_section {{ border-right: 1px solid var(--line); }} .side_section:nth-child(2n) {{ border-right: 0; }} }}
@media (max-width: 680px) {{ .app_shell {{ padding: 16px 12px 28px; }} .topbar {{ display: block; }} .top_stats {{ justify-content: flex-start; margin-top: 16px; }} .board_panel {{ padding: 10px; }} .board_stage {{ padding: 5px; }} .side_panel {{ display: block; }} .side_section {{ border-right: 0; }} }}
</style>
</head>
<body>
<main class="app_shell">
  <header class="topbar">
    <div>
      <div class="kicker">D22 · STM32F411 carrier · Rev B</div>
      <h1>焊接对照图</h1>
      <p class="subtitle">鼠标悬停或点击位号，右侧会显示元件值、封装、坐标和连接网络。</p>
    </div>
    <div class="top_stats" aria-label="板卡统计">
      <div class="stat"><strong>{len(components)}</strong><span>已装配位号</span></div>
      <div class="stat"><strong>100 × 80</strong><span>板框尺寸 mm</span></div>
      <div class="stat"><strong>TOP</strong><span>视图方向</span></div>
    </div>
  </header>
  <section class="workspace">
    <section class="board_panel" aria-label="PCB 顶视图">
      <div class="panel_head"><h2>PCB 顶视图 · 元件面</h2><div class="mode_note">坐标原点沿用 KiCad，单位 mm</div></div>
      <div class="board_stage">
        <svg class="board_svg" viewBox="0 0 100 80" role="img" aria-label="D22 Rev B PCB 元件位置图">
          <defs>
            <pattern id="minor_grid" width="5" height="5" patternUnits="userSpaceOnUse"><path d="M 5 0 L 0 0 0 5" fill="none" class="grid_line"/></pattern>
          </defs>
          <rect class="board_outline" x="0.5" y="0.5" width="99" height="79" rx="1.2"/>
          <rect x="0.7" y="0.7" width="98.6" height="78.6" fill="url(#minor_grid)" opacity=".55" pointer-events="none"/>
          <path class="board_mark" d="M 4 7 H 16 M 4 7 V 19 M 96 7 H 84 M 96 7 V 19 M 4 73 H 16 M 4 73 V 61 M 96 73 H 84 M 96 73 V 61"/>
          <text class="grid_label" x="2" y="79">X 0</text><text class="grid_label" x="93" y="79">X 100</text>
          <text class="grid_label" x="1.3" y="3">Y 0</text><text class="grid_label" x="1.3" y="78">Y 80</text>
          <g aria-label="安装孔">
            <circle class="mount_hole" cx="3" cy="3" r="1.65"/><circle class="mount_inner" cx="3" cy="3" r=".75"/>
            <circle class="mount_hole" cx="97" cy="3" r="1.65"/><circle class="mount_inner" cx="97" cy="3" r=".75"/>
            <circle class="mount_hole" cx="3" cy="77" r="1.65"/><circle class="mount_inner" cx="3" cy="77" r=".75"/>
            <circle class="mount_hole" cx="97" cy="77" r="1.65"/><circle class="mount_inner" cx="97" cy="77" r=".75"/>
          </g>
          {svg_components}
        </svg>
      </div>
      <div class="legend" aria-label="图例">
        <span class="legend_item"><i class="swatch swatch_body"></i>封装主体</span>
        <span class="legend_item"><i class="swatch swatch_pad"></i>焊盘</span>
        <span class="legend_item"><i class="swatch swatch_hover"></i>悬停 / 已选中</span>
        <span class="legend_item">按 Esc 清除锁定</span>
      </div>
    </section>
    <aside class="side_panel">
      <section class="side_section">
        <h2>查找元件</h2>
        <div class="controls">
          <label class="control_label" for="search_input">位号、值或功能</label>
          <input id="search_input" type="search" placeholder="例如 R1、MP1584、SWD" autocomplete="off">
          <label class="control_label" for="category_select">类别</label>
          <select id="category_select"><option value="all">全部类别</option>{category_options}</select>
        </div>
      </section>
      <section class="side_section">
        <h2>元件信息</h2>
        <div id="detail_empty" class="detail_empty">把鼠标放到板上元件，或者从下方清单选择位号。</div>
        <div id="detail_card" class="detail_card">
          <div class="detail_ref"><strong id="detail_reference"></strong><span id="detail_category"></span></div>
          <div class="detail_value" id="detail_value"></div>
          <dl class="detail_grid">
            <dt>功能</dt><dd id="detail_function"></dd>
            <dt>封装</dt><dd id="detail_package"></dd>
            <dt>位置</dt><dd id="detail_position"></dd>
            <dt>旋转</dt><dd id="detail_rotation"></dd>
            <dt>连接网络</dt><dd id="detail_nets" class="net_list"></dd>
            <dt>LCSC</dt><dd id="detail_lcsc"></dd>
          </dl>
        </div>
      </section>
      <section class="side_section">
        <h2>已装配清单</h2>
        <div class="table_wrap">
          <table><thead><tr><th>位号</th><th>值</th><th>类</th><th>坐标</th></tr></thead><tbody id="component_table">{table_rows}</tbody></table>
        </div>
      </section>
      <section class="side_section">
        <h2>焊接提示</h2>
        <p class="note"><strong>当前页面只显示实装坐标文件中的 47 个位号。</strong> C7、R13、J16 等 DNP 项目被排除，避免把未装配件当成必装件。</p>
        <p class="note">页面是离线静态文件，数据来自 <code>fabrication/base_board_pos.csv</code>、<code>fabrication/base_board_bom.csv</code>、<code>netlist.csv</code> 和 KiCad PCB 文件。先按位号核对丝印，再焊接。</p>
        <img class="reference_image" alt="D22 Rev B 底板三维参考图" src="data:image/png;base64,{image_data}">
      </section>
    </aside>
  </section>
</main>
<script>
const component_data = {data_json};
const component_by_reference = Object.fromEntries(component_data.map(item => [item.reference, item]));
const component_nodes = [...document.querySelectorAll('.component')];
const table_rows = [...document.querySelectorAll('#component_table tr')];
const search_input = document.querySelector('#search_input');
const category_select = document.querySelector('#category_select');
const detail_empty = document.querySelector('#detail_empty');
const detail_card = document.querySelector('#detail_card');
let active_reference = null;
let locked_reference = null;

function set_detail(item) {{
  if (!item) {{
    detail_empty.style.display = 'block';
    detail_card.classList.remove('visible');
    return;
  }}
  detail_empty.style.display = 'none';
  detail_card.classList.add('visible');
  document.querySelector('#detail_reference').textContent = item.reference;
  document.querySelector('#detail_category').textContent = item.category;
  document.querySelector('#detail_value').textContent = item.value;
  document.querySelector('#detail_function').textContent = item.function || '—';
  document.querySelector('#detail_package').textContent = item.footprint;
  document.querySelector('#detail_position').textContent = `X ${{item.x.toFixed(2)}} mm · Y ${{item.y.toFixed(2)}} mm · ${{item.side}}`;
  document.querySelector('#detail_rotation').textContent = `${{item.rot.toFixed(1)}}°`;
  const nets = document.querySelector('#detail_nets');
  nets.innerHTML = item.nets.length ? item.nets.map(net => `<span class="net_chip">${{net}}</span>`).join('') : '<span>—</span>';
  const lcsc = document.querySelector('#detail_lcsc');
  lcsc.innerHTML = item.lcsc ? `<a class="detail_link" href="${{item.url}}" target="_blank" rel="noreferrer">${{item.lcsc}}</a>` : '—';
}}

function clear_highlight() {{
  component_nodes.forEach(node => node.classList.remove('is_active'));
  table_rows.forEach(row => row.classList.remove('is_active'));
  active_reference = null;
}}

function highlight_reference(reference, lock = false) {{
  const item = component_by_reference[reference];
  if (!item) return;
  clear_highlight();
  active_reference = reference;
  if (lock) locked_reference = reference;
  document.querySelector(`.component-${{CSS.escape(reference)}}`).classList.add('is_active');
  document.querySelector(`#component_table tr[data-reference="${{CSS.escape(reference)}}"]`).classList.add('is_active');
  set_detail(item);
}}

function reset_lock() {{
  locked_reference = null;
  clear_highlight();
  set_detail(null);
}}

function matches_filter(item) {{
  const query = search_input.value.trim().toLowerCase();
  const category = category_select.value;
  const haystack = [item.reference, item.value, item.function, item.footprint, item.lcsc].join(' ').toLowerCase();
  return (!query || haystack.includes(query)) && (category === 'all' || item.category === category);
}}

function apply_filters() {{
  component_data.forEach(item => {{
    const visible = matches_filter(item);
    const node = document.querySelector(`.component-${{CSS.escape(item.reference)}}`);
    const row = document.querySelector(`#component_table tr[data-reference="${{CSS.escape(item.reference)}}"]`);
    node.style.display = visible ? '' : 'none';
    row.style.display = visible ? '' : 'none';
  }});
}}

component_nodes.forEach(node => {{
  const reference = node.dataset.reference;
  node.addEventListener('mouseenter', () => {{ if (!locked_reference) highlight_reference(reference); }});
  node.addEventListener('mouseleave', () => {{ if (!locked_reference) {{ clear_highlight(); set_detail(null); }} }});
  node.addEventListener('focus', () => {{ if (!locked_reference) highlight_reference(reference); }});
  node.addEventListener('blur', () => {{ if (!locked_reference) {{ clear_highlight(); set_detail(null); }} }});
  node.addEventListener('click', () => {{
    if (locked_reference === reference) reset_lock();
    else highlight_reference(reference, true);
  }});
  node.addEventListener('keydown', event => {{ if (event.key === 'Enter' || event.key === ' ') {{ event.preventDefault(); node.click(); }} }});
}});

table_rows.forEach(row => {{
  const reference = row.dataset.reference;
  row.addEventListener('mouseenter', () => {{ if (!locked_reference) highlight_reference(reference); }});
  row.addEventListener('mouseleave', () => {{ if (!locked_reference) {{ clear_highlight(); set_detail(null); }} }});
  row.addEventListener('click', () => {{ highlight_reference(reference, true); }});
  row.addEventListener('keydown', event => {{ if (event.key === 'Enter' || event.key === ' ') {{ event.preventDefault(); row.click(); }} }});
}});
search_input.addEventListener('input', apply_filters);
category_select.addEventListener('change', apply_filters);
document.addEventListener('keydown', event => {{ if (event.key === 'Escape') reset_lock(); }});
</script>
</body>
</html>
'''


def main() -> None:
    """生成焊接对照图并输出基本校验信息。"""
    components = make_component_rows()
    OUTPUT_PATH.write_text(make_html(components), encoding="utf-8")
    print(f"generated {OUTPUT_PATH} with {len(components)} fitted components")
    print("categories:", ", ".join(sorted({component['category'] for component in components})))
    missing = [component["reference"] for component in components if not component["pads"]]
    if missing:
        print("warning: no pads parsed for", ", ".join(missing))


if __name__ == "__main__":
    main()
