"""分批回放比较测试。"""

from __future__ import annotations

import importlib.util
from pathlib import Path


ROOT = Path(__file__).parents[3]
MODULE_PATH = ROOT / "software" / "imx6ull" / "tools" / "batch_replay.py"
SPEC = importlib.util.spec_from_file_location("batch_replay", MODULE_PATH)
assert SPEC is not None and SPEC.loader is not None
REPLAY = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(REPLAY)


def rows(count: int = 5) -> list[dict[str, str]]:
    return [{"tick": str(index), "control_u": f"{index * 0.1:.7f}"} for index in range(count)]


def test_batches_preserve_continuity_and_compare_values() -> None:
    report = REPLAY.compare_batches(rows(), rows(), ["control_u"], 2, 1e-6, 1e-6)
    assert report["passed"] is True
    assert report["batches"] == 3
    assert report["compared_rows"] == 5


def test_modified_output_is_located_by_tick_and_column() -> None:
    target = rows()
    target[3]["control_u"] = "9.0"
    report = REPLAY.compare_batches(rows(), target, ["control_u"], 2, 1e-6, 1e-6)
    assert report["passed"] is False
    assert report["first_failure"]["tick"] == "3"
    assert report["first_failure"]["column"] == "control_u"


def test_gap_and_duplicate_batches_are_rejected() -> None:
    target = rows()
    target[2]["tick"] = "4"
    report = REPLAY.compare_batches(rows(), target, ["control_u"], 2, 1e-6, 1e-6)
    assert report["passed"] is False
    assert report["first_failure"]["reason"] == "batch"
