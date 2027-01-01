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

    def __init__(self, message: str, index: int = 0) -> None:
        super().__init__(message)
        self.index = index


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
        expected = self.next_tick
        for index, row in enumerate(rows):
            try:
                tick = int(row["tick"])
            except (KeyError, TypeError, ValueError) as exc:
                raise BatchReplayError("批次缺少合法 tick", index) from exc
            if not 0 <= tick <= 0xffffffff:
                raise BatchReplayError(f"拍号超出 u32 范围，收到 {tick}", index)
            if expected is not None and tick != expected:
                raise BatchReplayError(f"拍号错误，期望 {expected}，收到 {tick}", index)
            expected = (tick + 1) & 0xffffffff
        self.next_tick = expected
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
    if (batch_size <= 0 or not columns or not math.isfinite(atol) or not math.isfinite(rtol)
            or atol < 0.0 or rtol < 0.0):
        report["passed"] = False
        report["first_failure"] = {"reason": "invalid_options"}
        return report
    if not reference or len(reference) != len(target):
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
            report["first_failure"] = {"row": offset + exc.index, "reason": "batch",
                                       "detail": str(exc)}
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
                error = abs(actual_value - expected_value)
                if math.isfinite(error):
                    report["max_abs_error"][column] = max(report["max_abs_error"][column], error)
                    passed = error <= atol + rtol * abs(expected_value)
                else:
                    report["max_abs_error"][column] = None
                    passed = False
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
    """读取回放或采集 CSV，保留原始 mcu_tick 并统一到 tick。"""

    with path.open("r", encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream)
        fields = reader.fieldnames or []
        if len(set(fields)) != len(fields):
            raise ValueError(f"{path} 列名重复")
        if not {"tick", "mcu_tick"}.intersection(fields):
            raise ValueError(f"{path} 缺少 tick 或 mcu_tick 列")
        rows = list(reader)
    if "mcu_tick" in fields:
        for row in rows:
            if "tick" in row and row["tick"] != row["mcu_tick"]:
                raise ValueError(f"{path} 的 tick 与 mcu_tick 不一致")
            row["tick"] = row["mcu_tick"]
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
