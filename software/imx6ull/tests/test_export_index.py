"""试验包导出索引测试。"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import sys


ROOT = Path(__file__).parents[3]
MODULE_PATH = ROOT / "software" / "imx6ull" / "tools" / "export_index.py"
SPEC = importlib.util.spec_from_file_location("export_index", MODULE_PATH)
assert SPEC is not None and SPEC.loader is not None
INDEX = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = INDEX
SPEC.loader.exec_module(INDEX)


def test_create_and_verify_export_index(tmp_path: Path) -> None:
    (tmp_path / "metadata.json").write_text(json.dumps({"run_id": "r1", "state": "complete",
                                                        "parameter_version": "p1"}), encoding="utf-8")
    (tmp_path / "records.csv").write_text("tick,control_u\n0,0\n", encoding="utf-8")
    (tmp_path / "raw.bin").write_bytes(b"raw")
    index = INDEX.create_export_index(tmp_path)
    assert index["package_state"] == "complete"
    assert len(index["files"]) == 3
    assert INDEX.verify_export_index(tmp_path)["metadata"]["run_id"] == "r1"


def test_tampered_export_is_rejected(tmp_path: Path) -> None:
    (tmp_path / "metadata.json").write_text("{}", encoding="utf-8")
    (tmp_path / "raw.bin").write_bytes(b"raw")
    INDEX.create_export_index(tmp_path)
    (tmp_path / "raw.bin").write_bytes(b"changed")
    try:
        INDEX.verify_export_index(tmp_path)
    except ValueError as exc:
        assert "校验失败" in str(exc)
    else:
        raise AssertionError("篡改试验包应被拒绝")
