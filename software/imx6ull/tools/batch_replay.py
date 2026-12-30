"""校验禁能回放的分批边界和逐拍输出。"""

from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path
from typing import Any, Mapping, Sequence


class BatchReplayError(ValueError):
    """批次边界或拍号不满足要求。"""


class BatchReplaySession:
    """维护跨批次连续的拍号状态。"""

    def __init__(self, first_tick: int | None = None) -> None:
        self.next_tick = first_tick
        self.batch_count = 0
        self.processed_rows = 0

    def submit_batch(self, rows: Sequence[Mapping[str, str]]) -> None:
        """提交一个批次，发现缺拍或重复时拒绝整个批次。"""

        if not rows:
            raise BatchReplayError("空批次")
        ticks: list[int] = []
        for row in rows:
            try:
                ticks.append(int(row["tick"]))
            except (KeyError, TypeError, ValueError) as exc:
                raise BatchReplayError("批次缺少合法 tick") from exc
        expected = ticks[0] if self.next_tick is None else self.next_tick
        if ticks[0] != expected:
            raise BatchReplayError(f"批次起点错误，期望 {expected}，收到 {ticks[0]}")
        for index, tick in enumerate(ticks):
            if tick != expected + index:
                raise BatchReplayError(f"批次内拍号错误，期望 {expected + index}，收到 {tick}")
        self.next_tick = ticks[-1] + 1
        self.batch_count += 1
        self.processed_rows += len(rows)


def compare_batches(reference: Sequence[Mapping[str, str]], target: Sequence[Mapping[str, str]],
                    columns: Sequence[str], batch_size: int, atol: float, rtol: float) -> dict[str, Any]:
    """分批检查拍号、行数和浮点列，并定位首个失败。"""

    report: dict[str, Any] = {
        "passed": True,
        "rows_reference": len(reference),
        "rows_target": len(target),
        "batches": 0,
        "compared_rows": 0,
        "max_abs_error": {column: 0.0 for column in columns},
        "first_failure": None,
    }
    if batch_size <= 0 or atol < 0.0 or rtol < 0.0:
        report["passed"] = False
        report["first_failure"] = {"reason": "invalid_options"}
        return report
    if len(reference) != len(target):
        report["passed"] = False
        report["first_failure"] = {"reason": "row_count"}
        return report
    reference_session = BatchReplaySession()
    target_session = BatchReplaySession()
    for offset in range(0, len(reference), batch_size):
        reference_batch = reference[offset:offset + batch_size]
        target_batch = target[offset:offset + batch_size]
        try:
            reference_session.submit_batch(reference_batch)
            target_session.submit_batch(target_batch)
        except BatchReplayError as exc:
            report["passed"] = False
            report["first_failure"] = {"row": offset, "reason": "batch", "detail": str(exc)}
            break
        report["batches"] += 1
        for index, (expected, actual) in enumerate(zip(reference_batch, target_batch, strict=True)):
            row_index = offset + index
            report["compared_rows"] = row_index + 1
            if expected.get("tick") != actual.get("tick"):
                report["passed"] = False
                report["first_failure"] = {"row": row_index, "reason": "tick",
                                            "reference": expected.get("tick"),
                                            "target": actual.get("tick")}
                break
            for column in columns:
                try:
                    expected_value = float(expected[column])
                    actual_value = float(actual[column])
                except (KeyError, TypeError, ValueError) as exc:
                    report["passed"] = False
                    report["first_failure"] = {"row": row_index, "reason": "column",
                                                "column": column, "detail": str(exc)}
                    break
                if not math.isfinite(expected_value) or not math.isfinite(actual_value):
                    passed = False
                    error = math.inf
                else:
                    error = abs(actual_value - expected_value)
                    passed = error <= atol + rtol * abs(expected_value)
                report["max_abs_error"][column] = max(report["max_abs_error"][column], error)
                if not passed:
                    report["passed"] = False
                    report["first_failure"] = {"row": row_index, "tick": expected.get("tick"),
                                                "reason": "value", "column": column,
                                                "reference": expected.get(column),
                                                "target": actual.get(column)}
                    break
            if not report["passed"]:
                break
        if not report["passed"]:
            break
    return report


def read_csv(path: Path) -> list[dict[str, str]]:
    """读取带 tick 列的 CSV。"""

    with path.open("r", encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    if rows and "tick" not in rows[0]:
        raise ValueError(f"{path} 缺少 tick 列")
    return rows


def main() -> int:
    parser = argparse.ArgumentParser(description="分批比较两份回放 CSV")
    parser.add_argument("--reference", required=True, type=Path)
    parser.add_argument("--target", required=True, type=Path)
    parser.add_argument("--columns", default="control_u")
    parser.add_argument("--batch-size", type=int, default=64)
    parser.add_argument("--atol", type=float, default=1e-6)
    parser.add_argument("--rtol", type=float, default=1e-6)
    args = parser.parse_args()
    try:
        report = compare_batches(read_csv(args.reference), read_csv(args.target),
                                 [column.strip() for column in args.columns.split(",") if column.strip()],
                                 args.batch_size, args.atol, args.rtol)
    except ValueError as exc:
        report = {"passed": False, "error": str(exc)}
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report.get("passed", False) else 1


if __name__ == "__main__":
    raise SystemExit(main())
