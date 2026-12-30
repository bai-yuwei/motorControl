"""部署包模板测试。"""

from __future__ import annotations

import importlib.util
import json
import zipfile
from pathlib import Path


ROOT = Path(__file__).parents[3]
MODULE_PATH = ROOT / "software" / "imx6ull" / "tools" / "deployment.py"
SPEC = importlib.util.spec_from_file_location("deployment", MODULE_PATH)
assert SPEC is not None and SPEC.loader is not None
DEPLOYMENT = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(DEPLOYMENT)


def test_bundle_contains_manifest_and_recovery_scripts(tmp_path: Path) -> None:
    program = tmp_path / "imx6ull_host"
    config = tmp_path / "config.template.json"
    bundle = tmp_path / "deploy.zip"
    program.write_bytes(b"host-binary")
    config.write_text('{"mode":"read_only_standby"}\n', encoding="utf-8")

    manifest = DEPLOYMENT.create_bundle(bundle, program, config, "0.1.0", 1, "test-abi")
    assert manifest["service_mode"] == "read_only_standby"
    assert manifest["auto_authorize"] is False
    with zipfile.ZipFile(bundle) as archive:
        names = set(archive.namelist())
        assert {"imx6ull_host", "config.template.json", "manifest.json", "install.sh", "rollback.sh"} <= names
        stored_manifest = json.loads(archive.read("manifest.json"))
        assert stored_manifest["files"][0]["sha256"] == DEPLOYMENT.sha256_file(program)
        assert "PREVIOUS_DIR" in archive.read("rollback.sh").decode("utf-8")
