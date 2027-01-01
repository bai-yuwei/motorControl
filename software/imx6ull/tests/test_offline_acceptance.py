"""离线验收汇总器测试。"""

from __future__ import annotations

import importlib.util
from pathlib import Path
import sys


ROOT = Path(__file__).parents[3]
MODULE_PATH = ROOT / "software" / "imx6ull" / "tools" / "offline_acceptance.py"
SPEC = importlib.util.spec_from_file_location("offline_acceptance", MODULE_PATH)
assert SPEC is not None and SPEC.loader is not None
ACCEPTANCE = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = ACCEPTANCE
SPEC.loader.exec_module(ACCEPTANCE)


def test_run_check_captures_success_and_failure(tmp_path: Path) -> None:
    passed = ACCEPTANCE.run_check("success", ["python", "-c", "print('ok')"], tmp_path)
    failed = ACCEPTANCE.run_check("failure", ["python", "-c", "raise SystemExit(3)"], tmp_path)
    assert passed.passed is True
    assert "ok" in passed.output
    assert failed.passed is False
    assert failed.returncode == 3


def test_run_check_reports_missing_command(tmp_path: Path) -> None:
    result = ACCEPTANCE.run_check("missing", ["__command_that_does_not_exist__"], tmp_path)
    assert result.passed is False
    assert result.returncode == 127
    assert "无法启动命令" in result.output


def test_run_acceptance_configures_a_new_build_directory(tmp_path: Path, monkeypatch) -> None:
    build_dir = tmp_path / "build"
    calls = []

    def fake_run_check(name, command, cwd):
        calls.append((name, command, cwd))
        return ACCEPTANCE.CheckResult(name, True, 0, "ok")

    monkeypatch.setattr(ACCEPTANCE, "run_check", fake_run_check)
    report = ACCEPTANCE.run_acceptance(ROOT, build_dir)
    assert report["passed"] is True
    assert report["checks"][0]["name"] == "cmake_configure"
    assert calls[0][1][:4] == ["cmake", "-S", "software/imx6ull", "-B"]
    assert "-G" in calls[0][1]
