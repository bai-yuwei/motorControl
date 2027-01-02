"""通过合成的 procfs 字段检查板端采样口径。"""

import ast
from pathlib import Path
import sys

import pytest

TOOLS = Path(__file__).resolve().parents[1] / "tools"
sys.path.insert(0, str(TOOLS))
import board_monitor as monitor


def test_stat_with_parentheses_and_cpu_delta() -> None:
    """进程名内含空格和右括号，utime/stime 与启动拍号仍按 Linux 字段解析。"""
    line = "632 (test ) worker) S " + "0 " * 10 + "77 18 0 0 20 0 1 0 1211 9752576 1896"
    assert monitor.parse_stat(line) == (1211, 95)
    before = dict(pid=632, start_ticks=1211, cpu_ticks=95, monotonic_s=1.5)
    after = dict(before, cpu_ticks=100, monotonic_s=3.5)
    assert monitor.cpu_percent(before, after, 100) == pytest.approx(2.5)
    for invalid in (dict(after, pid=633), dict(after, start_ticks=9999),
                    dict(after, cpu_ticks=94), dict(after, monotonic_s=1.5)):
        with pytest.raises(ValueError):
            monitor.cpu_percent(before, invalid, 100)


def test_python35_grammar() -> None:
    ast.parse((TOOLS / "board_monitor.py").read_text(encoding="utf-8"), feature_version=(3, 5))
