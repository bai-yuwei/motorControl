"""板端 Python 3.5 UART 诊断脚本测试。"""

from __future__ import annotations

import ast
import importlib.util
from pathlib import Path


ROOT = Path(__file__).parents[3]
SCRIPT = ROOT / "software" / "imx6ull" / "tools" / "uart_diagnostic_legacy.py"
SPEC = importlib.util.spec_from_file_location("uart_diagnostic_legacy", SCRIPT)
assert SPEC is not None and SPEC.loader is not None
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def test_protocol_vector_and_crc() -> None:
    assert MODULE.crc16(bytes.fromhex("010100007856341200000000")) == 0xD355
    frame = MODULE.encode_frame(0x01, 0x12345678, 0)
    assert frame.hex(" ") == "a5 5a 01 01 00 00 78 56 34 12 00 00 00 00 55 d3"


def test_script_uses_python_35_compatible_syntax() -> None:
    ast.parse(SCRIPT.read_text(encoding="utf-8"), filename=str(SCRIPT), feature_version=(3, 5))
