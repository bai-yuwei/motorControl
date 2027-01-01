"""生成 i.MX6ULL 主机程序的可回退部署包模板。"""

from __future__ import annotations

import argparse
import hashlib
import json
import zipfile
from datetime import datetime, timezone
from pathlib import Path


INSTALL_SCRIPT = """#!/bin/sh
set -eu
PACKAGE_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
TARGET_DIR=${IMX6ULL_TARGET_DIR:-/opt/dc-servo-lab}
PREVIOUS_DIR="$TARGET_DIR.previous"
INIT_TARGET=/etc/init.d/dc-servo-readonly

disable_init_links() {
    for directory in /etc/rc2.d /etc/rc3.d /etc/rc4.d /etc/rc5.d; do
        [ -d "$directory" ] && rm -f "$directory/S85dc-servo-readonly"
    done
    for directory in /etc/rc0.d /etc/rc1.d /etc/rc6.d; do
        [ -d "$directory" ] && rm -f "$directory/K15dc-servo-readonly"
    done
}

enable_init_links() {
    for directory in /etc/rc2.d /etc/rc3.d /etc/rc4.d /etc/rc5.d; do
        [ -d "$directory" ] && ln -sf ../init.d/dc-servo-readonly "$directory/S85dc-servo-readonly"
    done
    for directory in /etc/rc0.d /etc/rc1.d /etc/rc6.d; do
        [ -d "$directory" ] && ln -sf ../init.d/dc-servo-readonly "$directory/K15dc-servo-readonly"
    done
}

if [ -x "$INIT_TARGET" ]; then
    "$INIT_TARGET" stop || true
fi
disable_init_links
mkdir -p "$TARGET_DIR"
if [ -d "$TARGET_DIR" ]; then
    rm -rf "$PREVIOUS_DIR"
    cp -a "$TARGET_DIR" "$PREVIOUS_DIR"
fi
cp "$PACKAGE_DIR/imx6ull_host" "$TARGET_DIR/imx6ull_host"
cp "$PACKAGE_DIR/config.template.json" "$TARGET_DIR/config.template.json"
cp "$PACKAGE_DIR/manifest.json" "$TARGET_DIR/manifest.json"
cp "$PACKAGE_DIR/rollback.sh" "$TARGET_DIR/rollback.sh"
cp "$PACKAGE_DIR/read_only_service.py" "$TARGET_DIR/read_only_service.py"
cp "$PACKAGE_DIR/dc_servo_readonly.init.sh" "$TARGET_DIR/dc_servo_readonly.init.sh"
cp "$PACKAGE_DIR/uart_session.py" "$TARGET_DIR/uart_session.py"
cp "$PACKAGE_DIR/uart_diagnostic.py" "$TARGET_DIR/uart_diagnostic.py"
cp "$PACKAGE_DIR/pseudo_terminal.py" "$TARGET_DIR/pseudo_terminal.py"
chmod 0755 "$TARGET_DIR/imx6ull_host"
chmod 0755 "$TARGET_DIR/rollback.sh"
chmod 0755 "$TARGET_DIR/read_only_service.py"
chmod 0755 "$TARGET_DIR/dc_servo_readonly.init.sh"
chmod 0644 "$TARGET_DIR/uart_session.py" "$TARGET_DIR/uart_diagnostic.py" "$TARGET_DIR/pseudo_terminal.py"
cp "$PACKAGE_DIR/dc_servo_readonly.init.sh" "$INIT_TARGET"
chmod 0755 "$INIT_TARGET"
enable_init_links
"$TARGET_DIR/imx6ull_host" --version
"$TARGET_DIR/imx6ull_host" --build-info
"$INIT_TARGET" start
"""

ROLLBACK_SCRIPT = """#!/bin/sh
set -eu
TARGET_DIR=${IMX6ULL_TARGET_DIR:-/opt/dc-servo-lab}
PREVIOUS_DIR="$TARGET_DIR.previous"
INIT_TARGET=/etc/init.d/dc-servo-readonly

disable_init_links() {
    for directory in /etc/rc2.d /etc/rc3.d /etc/rc4.d /etc/rc5.d; do
        [ -d "$directory" ] && rm -f "$directory/S85dc-servo-readonly"
    done
    for directory in /etc/rc0.d /etc/rc1.d /etc/rc6.d; do
        [ -d "$directory" ] && rm -f "$directory/K15dc-servo-readonly"
    done
}

if [ -x "$INIT_TARGET" ]; then
    "$INIT_TARGET" stop || true
fi
disable_init_links
if [ ! -d "$PREVIOUS_DIR" ]; then
    echo "没有可回退版本" >&2
    exit 2
fi
rm -rf "$TARGET_DIR"
mv "$PREVIOUS_DIR" "$TARGET_DIR"
"$TARGET_DIR/imx6ull_host" --version
if [ -f "$TARGET_DIR/dc_servo_readonly.init.sh" ]; then
    cp "$TARGET_DIR/dc_servo_readonly.init.sh" "$INIT_TARGET"
    chmod 0755 "$INIT_TARGET"
    for directory in /etc/rc2.d /etc/rc3.d /etc/rc4.d /etc/rc5.d; do
        [ -d "$directory" ] && ln -sf ../init.d/dc-servo-readonly "$directory/S85dc-servo-readonly"
    done
    for directory in /etc/rc0.d /etc/rc1.d /etc/rc6.d; do
        [ -d "$directory" ] && ln -sf ../init.d/dc-servo-readonly "$directory/K15dc-servo-readonly"
    done
    "$INIT_TARGET" start
else
    rm -f "$INIT_TARGET"
fi
"""

SERVICE_SCRIPT_PATH = Path(__file__).with_name("read_only_service.py")
INIT_SCRIPT_PATH = Path(__file__).with_name("dc_servo_readonly.init.sh")
UART_SESSION_PATH = Path(__file__).with_name("uart_session.py")
UART_DIAGNOSTIC_PATH = Path(__file__).with_name("uart_diagnostic.py")
PSEUDO_TERMINAL_PATH = Path(__file__).with_name("pseudo_terminal.py")


def sha256_file(path: Path) -> str:
    """计算文件 SHA-256。"""

    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def build_manifest(program: Path, config_template: Path, version: str, protocol_version: int,
                   target_abi: str, service_script: Path = SERVICE_SCRIPT_PATH,
                   init_script: Path = INIT_SCRIPT_PATH) -> dict:
    """构造部署清单。"""

    files = [
        {"name": "imx6ull_host", "sha256": sha256_file(program)},
        {"name": "config.template.json", "sha256": sha256_file(config_template)},
        {"name": "read_only_service.py", "sha256": sha256_file(service_script)},
        {"name": "dc_servo_readonly.init.sh", "sha256": sha256_file(init_script)},
        {"name": "uart_session.py", "sha256": sha256_file(UART_SESSION_PATH)},
        {"name": "uart_diagnostic.py", "sha256": sha256_file(UART_DIAGNOSTIC_PATH)},
        {"name": "pseudo_terminal.py", "sha256": sha256_file(PSEUDO_TERMINAL_PATH)},
    ]
    return {
        "manifest_version": "1",
        "host_version": version,
        "protocol_version": protocol_version,
        "target_abi": target_abi,
        "created_utc": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "files": files,
        "service_mode": "read_only_standby",
        "service_bind": "127.0.0.1",
        "service_port": 19090,
        "auto_authorize": False,
        "auto_run": False,
    }


def create_bundle(output: Path, program: Path, config_template: Path, version: str,
                  protocol_version: int, target_abi: str) -> dict:
    """创建 zip 部署包并返回清单。"""

    manifest = build_manifest(program, config_template, version, protocol_version, target_abi)
    output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.write(program, "imx6ull_host")
        archive.write(config_template, "config.template.json")
        archive.write(SERVICE_SCRIPT_PATH, "read_only_service.py")
        archive.write(INIT_SCRIPT_PATH, "dc_servo_readonly.init.sh")
        archive.write(UART_SESSION_PATH, "uart_session.py")
        archive.write(UART_DIAGNOSTIC_PATH, "uart_diagnostic.py")
        archive.write(PSEUDO_TERMINAL_PATH, "pseudo_terminal.py")
        archive.writestr("manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2) + "\n")
        archive.writestr("install.sh", INSTALL_SCRIPT)
        archive.writestr("rollback.sh", ROLLBACK_SCRIPT)
    return manifest


def verify_bundle(bundle: Path) -> dict:
    """校验部署包清单、路径和文件哈希。"""

    with zipfile.ZipFile(bundle) as archive:
        names = set(archive.namelist())
        if "manifest.json" not in names:
            raise ValueError("部署包缺少 manifest.json")
        manifest = json.loads(archive.read("manifest.json"))
        if manifest.get("service_mode") != "read_only_standby":
            raise ValueError("部署包服务模式必须是只读待机")
        if manifest.get("auto_authorize") or manifest.get("auto_run"):
            raise ValueError("部署包禁止自动授权和自动运行")
        for item in manifest.get("files", []):
            name = item.get("name")
            if not isinstance(name, str) or Path(name).name != name or name not in names:
                raise ValueError(f"部署包文件路径非法或缺失: {name}")
            digest = hashlib.sha256(archive.read(name)).hexdigest()
            if digest != item.get("sha256"):
                raise ValueError(f"部署包文件校验失败: {name}")
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser(description="生成 i.MX6ULL 可回退部署包")
    parser.add_argument("--program", type=Path, required=True)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--version", required=True)
    parser.add_argument("--protocol", type=int, default=1)
    parser.add_argument("--abi", default="arm-linux-gnueabihf-hard-float")
    args = parser.parse_args()
    manifest = create_bundle(args.output, args.program, args.config, args.version,
                             args.protocol, args.abi)
    print(json.dumps(manifest, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
