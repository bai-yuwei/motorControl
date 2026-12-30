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
