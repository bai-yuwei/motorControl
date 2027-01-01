"""运行 i.MX6ULL 主机侧离线验收并输出 JSON 报告。"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from dataclasses import asdict, dataclass
from pathlib import Path


@dataclass
class CheckResult:
    """单项命令结果。"""

    name: str
    passed: bool
    returncode: int
    output: str


def run_check(name: str, command: list[str], cwd: Path) -> CheckResult:
    """运行命令并收集输出。"""

    try:
        completed = subprocess.run(command, cwd=cwd, capture_output=True, text=True, check=False)
    except OSError as error:
        return CheckResult(name, False, 127, f"无法启动命令: {error}")
    output = (completed.stdout + completed.stderr).strip()
    return CheckResult(name, completed.returncode == 0, completed.returncode, output)


def run_acceptance(root: Path, build_dir: Path, skip_build: bool = False) -> dict:
    """执行离线验收命令并返回结构化报告。"""

    python = sys.executable
    host = build_dir / "imx6ull_host.exe"
    checks: list[CheckResult] = []
    if not skip_build:
        if not (build_dir / "CMakeCache.txt").is_file():
            checks.append(run_check(
                "cmake_configure",
                [
                    "cmake", "-S", "software/imx6ull", "-B", str(build_dir),
                    "-G", "Ninja",
                    "-DIMX6ULL_BUILD_TESTS=ON",
                ],
                root,
            ))
            if not checks[-1].passed:
                return {
                    "passed": False,
                    "checks": [asdict(check) for check in checks],
                }
        checks.append(run_check("cmake_build", ["cmake", "--build", str(build_dir), "--parallel"], root))
    checks.append(run_check("ctest", ["ctest", "--test-dir", str(build_dir), "--output-on-failure"], root))
    checks.append(run_check("host_self_test", [str(host), "--self-test"], root))
    checks.append(run_check(
        "input_validation",
        [python, "software/imx6ull/tools/validate_inputs.py", "sims/params/params.json",
         "sims/params/scenarios/step_2_6_smoke.json"],
        root,
    ))
    checks.append(run_check(
        "python_tests", [python, "-B", "-m", "pytest", "software/imx6ull/tests", "-q"], root
    ))
    return {
        "passed": all(check.passed for check in checks),
        "checks": [asdict(check) for check in checks],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="运行 i.MX6ULL 离线验收")
    parser.add_argument("--root", type=Path, default=Path(__file__).parents[3])
    parser.add_argument("--build-dir", type=Path, default=Path("build/imx6ull-clean2"))
    parser.add_argument("--skip-build", action="store_true")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    root = args.root.resolve()
    build_dir = args.build_dir if args.build_dir.is_absolute() else root / args.build_dir
    report = run_acceptance(root, build_dir, args.skip_build)
    rendered = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        args.output.write_text(rendered, encoding="utf-8")
    print(rendered, end="")
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
