"""板端 Python 3.5 UART 诊断脚本测试。"""

from __future__ import annotations

import ast
import importlib.util
import json
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest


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


@pytest.mark.parametrize("hello, expected", [
    ((1, 2, b""), ["hello"]),
    ((2, 0, b""), ["hello"]),
    ((0, 1, b"\x01"), ["hello"]),
    ((0, 0, b"\x01"), ["hello", "version"]),
])
def test_cli_stops_after_rejection(monkeypatch, capsys, hello, expected) -> None:
    """握手失败不得再发请求，D29 不支持版本查询也不能报成功。"""
    commands = []

    def exchange(fd, command, session, sequence, **kwargs):
        commands.append(command)
        return hello if command == 1 else (1, 4, b"")

    monkeypatch.setattr(MODULE, "os", SimpleNamespace(
        open=lambda *args: 42, close=lambda fd: None, O_RDWR=2, O_NOCTTY=0, O_NONBLOCK=0,
    ))
    monkeypatch.setattr(MODULE, "configure_serial", lambda *args: None)
    monkeypatch.setattr(MODULE, "exchange", exchange)
    monkeypatch.setattr(sys, "argv", ["diag", "--device", "fake", "version"])
    rc = MODULE.main()
    assert commands == ([1] if len(expected) == 1 else [1, 5])
    assert rc != 0
    report = json.loads(capsys.readouterr().out)
    assert list(report) == expected
    assert report["hello"]["error"] == hello[1]
