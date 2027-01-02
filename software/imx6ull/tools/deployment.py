"""生成 i.MX6ULL 主机程序的可回退部署包模板。"""

from __future__ import annotations

import argparse
import hashlib
import json
import stat
import zipfile
from datetime import datetime, timezone
from pathlib import Path

if __package__:
    from .verify_install import REQUIRED, check_manifest
else:
    from verify_install import REQUIRED, check_manifest


INSTALL_SCRIPT = """#!/bin/sh
set -eu
PACKAGE_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
python3 -B "$PACKAGE_DIR/verify_install.py" "$PACKAGE_DIR"
TARGET_DIR=${IMX6ULL_TARGET_DIR:-/opt/dc-servo-lab}
PREVIOUS_DIR="$TARGET_DIR.previous"
INIT_TARGET=/etc/init.d/dc-servo-readonly

disable_init_links() {
    for directory in /etc/rc2.d /etc/rc3.d /etc/rc4.d /etc/rc5.d; do
        [ -d "$directory" ] || continue
        rm -f "$directory/S85dc-servo-readonly"
    done
    for directory in /etc/rc0.d /etc/rc1.d /etc/rc6.d; do
        [ -d "$directory" ] || continue
        rm -f "$directory/K15dc-servo-readonly"
    done
}

enable_init_links() {
    for directory in /etc/rc2.d /etc/rc3.d /etc/rc4.d /etc/rc5.d; do
        [ -d "$directory" ] || continue
        ln -sf ../init.d/dc-servo-readonly "$directory/S85dc-servo-readonly"
    done
    for directory in /etc/rc0.d /etc/rc1.d /etc/rc6.d; do
        [ -d "$directory" ] || continue
        ln -sf ../init.d/dc-servo-readonly "$directory/K15dc-servo-readonly"
    done
}

if [ -d "$TARGET_DIR" ]; then
    [ "$(cd "$TARGET_DIR" && pwd)" != "$PACKAGE_DIR" ] || exit 2
fi
# 解包目录内验证新程序可执行，不合格时不停止服务、不替换备份。
chmod 0755 "$PACKAGE_DIR/imx6ull_host"
"$PACKAGE_DIR/imx6ull_host" --self-test
"$PACKAGE_DIR/imx6ull_host" --version
"$PACKAGE_DIR/imx6ull_host" --build-info
if [ -x "$TARGET_DIR/imx6ull_host" ]; then
    # 兼容旧清单，独立记录回退目录中实际备份的程序和脚本。
    BACKUP=$(mktemp -d "$TARGET_DIR.backup.XXXXXX")
    cp -a "$TARGET_DIR/." "$BACKUP/"
    (cd "$BACKUP" && sha256sum imx6ull_host *.py *.sh *.json > .rollback.sha256)
    rm -rf "$PREVIOUS_DIR"
    mv "$BACKUP" "$PREVIOUS_DIR"
fi
if [ -x "$INIT_TARGET" ]; then
    "$INIT_TARGET" stop
fi
disable_init_links
mkdir -p "$TARGET_DIR"
cp "$PACKAGE_DIR/imx6ull_host" "$TARGET_DIR/imx6ull_host"
cp "$PACKAGE_DIR/config.template.json" "$TARGET_DIR/config.template.json"
cp "$PACKAGE_DIR/manifest.json" "$TARGET_DIR/manifest.json"
cp "$PACKAGE_DIR/verify_install.py" "$TARGET_DIR/verify_install.py"
cp "$PACKAGE_DIR/board_monitor.py" "$TARGET_DIR/board_monitor.py"
cp "$PACKAGE_DIR/install.sh" "$TARGET_DIR/install.sh"
cp "$PACKAGE_DIR/rollback.sh" "$TARGET_DIR/rollback.sh"
cp "$PACKAGE_DIR/read_only_service.py" "$TARGET_DIR/read_only_service.py"
cp "$PACKAGE_DIR/dc_servo_readonly.init.sh" "$TARGET_DIR/dc_servo_readonly.init.sh"
cp "$PACKAGE_DIR/uart_diagnostic_legacy.py" "$TARGET_DIR/uart_diagnostic_legacy.py"
chmod 0755 "$TARGET_DIR/imx6ull_host"
chmod 0755 "$TARGET_DIR/rollback.sh"
chmod 0755 "$TARGET_DIR/read_only_service.py"
chmod 0755 "$TARGET_DIR/dc_servo_readonly.init.sh"
chmod 0644 "$TARGET_DIR/uart_diagnostic_legacy.py"
python3 -B "$TARGET_DIR/verify_install.py" "$TARGET_DIR"
cp "$PACKAGE_DIR/dc_servo_readonly.init.sh" "$INIT_TARGET"
chmod 0755 "$INIT_TARGET"
enable_init_links
"$INIT_TARGET" start
"""

ROLLBACK_SCRIPT = """#!/bin/sh
set -eu
TARGET_DIR=${IMX6ULL_TARGET_DIR:-/opt/dc-servo-lab}
PREVIOUS_DIR="$TARGET_DIR.previous"
INIT_TARGET=/etc/init.d/dc-servo-readonly

disable_init_links() {
    for directory in /etc/rc2.d /etc/rc3.d /etc/rc4.d /etc/rc5.d; do
        [ -d "$directory" ] || continue
        rm -f "$directory/S85dc-servo-readonly"
    done
    for directory in /etc/rc0.d /etc/rc1.d /etc/rc6.d; do
        [ -d "$directory" ] || continue
        rm -f "$directory/K15dc-servo-readonly"
    done
}

if [ ! -x "$PREVIOUS_DIR/imx6ull_host" ]; then
    echo "没有可回退版本" >&2
    exit 2
fi
(cd "$PREVIOUS_DIR" && sha256sum -c .rollback.sha256)
"$PREVIOUS_DIR/imx6ull_host" --self-test
SAVED="$TARGET_DIR.before-rollback.$$"
[ ! -e "$SAVED" ] || exit 2
if [ -x "$INIT_TARGET" ]; then
    "$INIT_TARGET" stop
fi
disable_init_links
mv "$TARGET_DIR" "$SAVED"
if ! mv "$PREVIOUS_DIR" "$TARGET_DIR"; then
    mv "$SAVED" "$TARGET_DIR"
    exit 2
fi
echo "回退前版本保存在 $SAVED"
"$TARGET_DIR/imx6ull_host" --version
if [ -f "$TARGET_DIR/dc_servo_readonly.init.sh" ]; then
    cp "$TARGET_DIR/dc_servo_readonly.init.sh" "$INIT_TARGET"
    chmod 0755 "$INIT_TARGET"
    for directory in /etc/rc2.d /etc/rc3.d /etc/rc4.d /etc/rc5.d; do
        [ -d "$directory" ] || continue
        ln -sf ../init.d/dc-servo-readonly "$directory/S85dc-servo-readonly"
    done
    for directory in /etc/rc0.d /etc/rc1.d /etc/rc6.d; do
        [ -d "$directory" ] || continue
        ln -sf ../init.d/dc-servo-readonly "$directory/K15dc-servo-readonly"
    done
    "$INIT_TARGET" start
else
    rm -f "$INIT_TARGET"
fi
"""

SERVICE_SCRIPT_PATH = Path(__file__).with_name("read_only_service.py")
INIT_SCRIPT_PATH = Path(__file__).with_name("dc_servo_readonly.init.sh")
UART_DIAGNOSTIC_LEGACY_PATH = Path(__file__).with_name("uart_diagnostic_legacy.py")
VERIFY_PATH = Path(__file__).with_name("verify_install.py")
MONITOR_PATH = Path(__file__).with_name("board_monitor.py")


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
        {"name": "uart_diagnostic_legacy.py", "sha256": sha256_file(UART_DIAGNOSTIC_LEGACY_PATH)},
        {"name": "verify_install.py", "sha256": sha256_file(VERIFY_PATH)},
        {"name": "board_monitor.py", "sha256": sha256_file(MONITOR_PATH)},
        {"name": "install.sh", "sha256": hashlib.sha256(INSTALL_SCRIPT.encode()).hexdigest()},
        {"name": "rollback.sh", "sha256": hashlib.sha256(ROLLBACK_SCRIPT.encode()).hexdigest()},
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

    manifest = build_manifest(program, config_template, version, protocol_version, target_abi,
                              SERVICE_SCRIPT_PATH, INIT_SCRIPT_PATH)
    output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.write(program, "imx6ull_host")
        archive.write(config_template, "config.template.json")
        archive.write(SERVICE_SCRIPT_PATH, "read_only_service.py")
        archive.write(INIT_SCRIPT_PATH, "dc_servo_readonly.init.sh")
        archive.write(UART_DIAGNOSTIC_LEGACY_PATH, "uart_diagnostic_legacy.py")
        archive.write(VERIFY_PATH, "verify_install.py")
        archive.write(MONITOR_PATH, "board_monitor.py")
        archive.writestr("manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2) + "\n")
        archive.writestr("install.sh", INSTALL_SCRIPT)
        archive.writestr("rollback.sh", ROLLBACK_SCRIPT)
    return verify_bundle(output)


def verify_bundle(bundle: Path) -> dict:
    """校验部署包清单、路径和文件哈希。"""

    with zipfile.ZipFile(bundle) as archive:
        names = archive.namelist()
        if len(names) != len(set(names)) or set(names) != REQUIRED | {"manifest.json"}:
            raise ValueError("部署包文件缺失、重复或含未登记的文件")
        for entry in archive.infolist():
            if stat.S_IFMT(entry.external_attr >> 16) not in (0, stat.S_IFREG):
                raise ValueError("部署包只允许普通文件")
        manifest = json.loads(archive.read("manifest.json"))

        def digest_for(name: str) -> str:
            with archive.open(name) as stream:
                return hashlib.file_digest(stream, "sha256").hexdigest()

        errors = check_manifest(manifest, digest_for)
        if errors:
            raise ValueError("部署包文件校验失败: " + ", ".join(errors))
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
