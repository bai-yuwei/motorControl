#!/usr/bin/env python3
"""比较禁能回放的逐拍 CSV，并输出可归档的 JSON 结果。"""

from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path
from typing import Any


def read_rows(path: Path) -> list[dict[str, str]]:
    """读取 CSV，要求包含 tick 列且拍号严格递增。"""
    with path.open("r", encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    if not rows or "tick" not in rows[0]:
        raise ValueError(f"{path} 缺少 tick 列或没有数据")
    previous: int | None = None
    for row in rows:
        try:
            tick = int(row["tick"])
        except (TypeError, ValueError) as exc:
            raise ValueError(f"{path} 含有非法 tick") from exc
        if previous is not None and tick != previous + 1:
            raise ValueError(f"{path} 在 {previous} 后缺少连续拍号")
        previous = tick
    return rows


def compare_rows(
    reference: list[dict[str, str]],
    target: list[dict[str, str]],
    columns: list[str],
    atol: float,
    rtol: float,
) -> dict[str, Any]:
    """按拍号和浮点容差比较两份记录。"""
    report: dict[str, Any] = {
        "passed": True,
        "rows_reference": len(reference),
        "rows_target": len(target),
        "compared_rows": 0,
        "max_abs_error": {column: 0.0 for column in columns},
        "first_failure": None,
    }
    if len(reference) != len(target):
        report["passed"] = False
        report["first_failure"] = {"reason": "row_count"}
        return report
    for index, (expected, actual) in enumerate(zip(reference, target, strict=True)):
        if expected.get("tick") != actual.get("tick"):
            report["passed"] = False
            report["first_failure"] = {
                "row": index,
                "reason": "tick",
                "reference": expected.get("tick"),
                "target": actual.get("tick"),
            }
            break
        for column in columns:
            try:
                reference_value = float(expected[column])
                target_value = float(actual[column])
            except (KeyError, TypeError, ValueError) as exc:
                raise ValueError(f"第 {index} 拍缺少或无法解析 {column}") from exc
            if not math.isfinite(reference_value) or not math.isfinite(target_value):
                passed = False
            else:
                error = abs(target_value - reference_value)
                report["max_abs_error"][column] = max(
                    report["max_abs_error"][column], error
                )
                passed = error <= atol + rtol * abs(reference_value)
            if not passed:
                report["passed"] = False
                report["first_failure"] = {
                    "row": index,
                    "tick": expected["tick"],
                    "column": column,
                    "reference": expected.get(column),
                    "target": actual.get(column),
                }
                break
        report["compared_rows"] = index + 1
        if not report["passed"]:
            break
    return report


def main() -> int:
    """读取参数、比较记录并输出 JSON。"""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference", required=True, type=Path)
    parser.add_argument("--target", required=True, type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--columns", default="control_u", help="逗号分隔的浮点列")
    parser.add_argument("--atol", type=float, default=1e-6)
    parser.add_argument("--rtol", type=float, default=1e-6)
    args = parser.parse_args()
    if args.atol < 0.0 or args.rtol < 0.0:
        parser.error("容差必须非负")
    try:
        report = compare_rows(
            read_rows(args.reference),
            read_rows(args.target),
            [column.strip() for column in args.columns.split(",") if column.strip()],
            args.atol,
            args.rtol,
        )
    except ValueError as exc:
        report = {"passed": False, "error": str(exc)}
    rendered = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        args.output.write_text(rendered, encoding="utf-8")
    print(rendered, end="")
    return 0 if report.get("passed", False) else 1


if __name__ == "__main__":
    raise SystemExit(main())
