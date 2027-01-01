"""分批回放比较测试。"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest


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


@pytest.mark.parametrize("data, columns, atol, rtol", [
    ([], ["control_u"], 0, 0),
    (rows(), [], 0, 0),
    (rows(), ["control_u"], float("inf"), 0),
    (rows(), ["control_u"], 0, float("nan")),
])
def test_vacuous_comparisons_never_pass(data, columns, atol, rtol) -> None:
    report = REPLAY.compare_batches(data, data, columns, 2, atol, rtol)
    assert not report["passed"]
    assert report["compared_rows"] == 0


def test_nonfinite_output_still_produces_standard_json() -> None:
    target = rows()
    target[1]["control_u"] = "nan"
    report = REPLAY.compare_batches(rows(), target, ["control_u"], 3, 0, 0)
    assert not report["passed"]
    assert report["first_failure"]["row"] == 1
    json.dumps(report, allow_nan=False)


def test_tick_wrap_and_precise_gap_location() -> None:
    reference = rows()
    for index, row in enumerate(reference):
        row["tick"] = str((0xfffffffe + index) & 0xffffffff)
    target = [row.copy() for row in reference]
    assert REPLAY.compare_batches(reference, target, ["control_u"], 2, 0, 0)["passed"]
    target[3]["tick"] = "2"
    report = REPLAY.compare_batches(reference, target, ["control_u"], 2, 0, 0)
    assert not report["passed"]
    assert report["first_failure"]["row"] == 3


@pytest.mark.parametrize("tick", ["-1", "4294967296"])
def test_out_of_range_tick_not_wrapped_silently(tick: str) -> None:
    data = [{"tick": tick, "control_u": "0"}]
    assert not REPLAY.compare_batches(data, data, ["control_u"], 1, 0, 0)["passed"]


def test_recording_csv_uses_mcu_tick(tmp_path: Path) -> None:
    path = tmp_path / "samples.csv"
    path.write_text("mcu_tick,feedback\n9,0.5\n", encoding="utf-8")
    sample = REPLAY.read_csv(path)[0]
    assert sample["tick"] == sample["mcu_tick"] == "9"


def test_ambiguous_tick_columns_are_rejected(tmp_path: Path) -> None:
    path = tmp_path / "samples.csv"
    path.write_text("tick,mcu_tick,feedback\n8,9,0.5\n", encoding="utf-8")
    with pytest.raises(ValueError):
        REPLAY.read_csv(path)
