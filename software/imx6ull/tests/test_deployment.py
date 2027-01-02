"""部署包模板测试。"""

from __future__ import annotations

import importlib.util
import json
import os
import shutil
import zipfile
from pathlib import Path
import subprocess
import sys

import pytest


ROOT = Path(__file__).parents[3]
MODULE_PATH = ROOT / "software" / "imx6ull" / "tools" / "deployment.py"
sys.path.insert(0, str(MODULE_PATH.parent))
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
        assert {"imx6ull_host", "config.template.json", "read_only_service.py",
                "dc_servo_readonly.init.sh", "uart_diagnostic_legacy.py", "board_monitor.py",
                "manifest.json", "install.sh",
                "rollback.sh"} <= names
        stored_manifest = json.loads(archive.read("manifest.json"))
        assert stored_manifest["files"][0]["sha256"] == DEPLOYMENT.sha256_file(program)
        assert stored_manifest["service_bind"] == "127.0.0.1"
        assert stored_manifest["service_port"] == 19090
        assert 'cp "$PACKAGE_DIR/rollback.sh" "$TARGET_DIR/rollback.sh"' in archive.read(
            "install.sh").decode("utf-8")
        assert 'cp "$PACKAGE_DIR/read_only_service.py" "$TARGET_DIR/read_only_service.py"' in archive.read(
            "install.sh").decode("utf-8")
        assert 'cp "$PACKAGE_DIR/uart_diagnostic_legacy.py" "$TARGET_DIR/uart_diagnostic_legacy.py"' in archive.read(
            "install.sh").decode("utf-8")
        assert "PREVIOUS_DIR" in archive.read("rollback.sh").decode("utf-8")
    assert DEPLOYMENT.verify_bundle(bundle)["host_version"] == "0.1.0"


def test_tampered_bundle_is_rejected(tmp_path: Path) -> None:
    program = tmp_path / "imx6ull_host"
    config = tmp_path / "config.template.json"
    bundle = tmp_path / "deploy.zip"
    tampered = tmp_path / "tampered.zip"
    program.write_bytes(b"host-binary")
    config.write_text('{"mode":"read_only_standby"}\n', encoding="utf-8")
    DEPLOYMENT.create_bundle(bundle, program, config, "0.1.0", 1, "test-abi")
    with zipfile.ZipFile(bundle) as source, zipfile.ZipFile(tampered, "w") as target:
        for item in source.infolist():
            data = source.read(item.filename)
            if item.filename == "imx6ull_host":
                data = b"tampered"
            target.writestr(item, data)
    try:
        DEPLOYMENT.verify_bundle(tampered)
    except ValueError as exc:
        assert "校验失败" in str(exc)
    else:
        raise AssertionError("篡改部署包应被拒绝")


@pytest.fixture
def bundle(tmp_path: Path) -> Path:
    program = tmp_path / "host"
    config = tmp_path / "config.json"
    program.write_bytes(b"offline host")
    config.write_text("{}", encoding="utf-8")
    output = tmp_path / "deploy.zip"
    DEPLOYMENT.create_bundle(output, program, config, "0.1.0", 1, "test-abi")
    return output


@pytest.mark.parametrize("change", [
    "install.sh", "rollback.sh", "unlisted", "missing", "empty", "duplicate",
    "missing_flag", "bind", "port", "repeat_entry",
])
def test_incomplete_or_inconsistent_bundle_is_rejected(bundle: Path, change: str) -> None:
    with zipfile.ZipFile(bundle) as source:
        files = {name: source.read(name) for name in source.namelist()}
    manifest = json.loads(files["manifest.json"])
    if change.endswith(".sh"):
        files[change] += b"# changed"
    elif change == "unlisted":
        files["extra.txt"] = b"unexpected"
    elif change == "missing":
        del files["rollback.sh"]
    elif change == "empty":
        manifest["files"] = []
    elif change == "duplicate":
        manifest["files"].append(manifest["files"][0])
    elif change == "missing_flag":
        del manifest["auto_run"]
    elif change == "bind":
        manifest["service_bind"] = "0.0.0.0"
    elif change == "port":
        manifest["service_port"] = 0
    files["manifest.json"] = json.dumps(manifest).encode()
    with zipfile.ZipFile(bundle, "w") as target:
        for name, data in files.items():
            target.writestr(name, data)
        if change == "repeat_entry":
            with pytest.warns(UserWarning):
                target.writestr("imx6ull_host", files["imx6ull_host"])
    with pytest.raises(ValueError):
        DEPLOYMENT.verify_bundle(bundle)


def test_extracted_files_are_checked_before_install(bundle: Path, tmp_path: Path) -> None:
    """只运行校验器，不运行安装脚本。"""
    folder = tmp_path / "payload"
    with zipfile.ZipFile(bundle) as archive:
        archive.extractall(folder)
    command = [sys.executable, "-B", str(folder / "verify_install.py"), str(folder)]
    subprocess.run(command, check=True, timeout=5)
    (folder / "imx6ull_host").write_bytes(b"other build")
    failed = subprocess.run(command, capture_output=True, timeout=5)
    assert failed.returncode != 0
    assert b"imx6ull_host" in failed.stderr


def test_staged_install_and_rollback_preflight(tmp_path: Path, monkeypatch) -> None:
    """将全部系统路径替换为测试目录，主程序和 init 用无硬件行为的脚本代替。"""
    if os.name == "nt":
        git = shutil.which("git")
        if not git:
            pytest.skip("未安装 Git for Windows")
        shell = Path(git).parents[1] / "bin/sh.exe"
    else:
        shell = Path("/bin/sh")
    if not shell.is_file():
        pytest.skip("未安装本机 sh")
    root = tmp_path.resolve()
    target = root / "installed"
    events = root / "events"
    (root / "etc/init.d").mkdir(parents=True)
    config = root / "config"
    config.write_bytes(b"{}")
    init = root / "mock_init"
    init.write_bytes(b'#!/bin/sh\necho "$1" >> events\n')
    for name in ("INSTALL_SCRIPT", "ROLLBACK_SCRIPT"):
        script = getattr(DEPLOYMENT, name).replace("/etc/", "./etc/")
        script = script.replace("python3 -B", '"$TEST_PYTHON" -B')
        assert "/etc/" not in script.replace("./etc/", "")
        monkeypatch.setattr(DEPLOYMENT, name, script)
    monkeypatch.setattr(DEPLOYMENT, "INIT_SCRIPT_PATH", init)
    env = dict(os.environ, IMX6ULL_TARGET_DIR=target.as_posix(), TEST_PYTHON=Path(sys.executable).as_posix())

    def run(script: Path, success: bool = True) -> None:
        assert script.resolve().is_relative_to(root)
        result = subprocess.run([str(shell), script.relative_to(root).as_posix()],
                                cwd=root, env=env, capture_output=True, timeout=15)
        assert (result.returncode == 0) == success, (result.stdout, result.stderr)

    for version in ("one", "two"):
        program = root / "host"
        program.write_bytes(("#!/bin/sh\necho " + version + "\n").encode())
        bundle = root / (version + ".zip")
        DEPLOYMENT.create_bundle(bundle, program, config, version, 1, "test")
        folder = root / version
        with zipfile.ZipFile(bundle) as archive:
            archive.extractall(folder)
        if version == "two":
            (folder / "imx6ull_host").write_bytes(b"changed")
            run(folder / "install.sh", False)
            assert events.read_text().splitlines() == ["start"]
            (folder / "imx6ull_host").write_bytes(program.read_bytes())
        run(folder / "install.sh")
        if version == "one":
            run(target / "rollback.sh", False)
            assert events.read_text().splitlines() == ["start"]
    # 即使清单自洽，新程序自检失败也不能影响常驻服务或覆盖回退副本。
    program.write_bytes(b"#!/bin/sh\nexit 1\n")
    DEPLOYMENT.create_bundle(bundle, program, config, "bad", 1, "test")
    with zipfile.ZipFile(bundle) as archive:
        archive.extractall(root / "bad")
    run(root / "bad/install.sh", False)
    assert events.read_text().splitlines() == ["start", "stop", "start"]
    previous = root / "installed.previous"
    verifier = previous / "verify_install.py"
    saved = verifier.read_bytes()
    verifier.unlink()
    # Windows 会锁住正在执行的脚本，从同版解包目录执行回退。
    run(folder / "rollback.sh", False)
    assert events.read_text().splitlines() == ["start", "stop", "start"]
    verifier.write_bytes(saved)
    run(folder / "rollback.sh")
    assert (target / "imx6ull_host").read_bytes().endswith(b"echo one\n")
    assert events.read_text().splitlines() == ["start", "stop", "start", "stop", "start"]
