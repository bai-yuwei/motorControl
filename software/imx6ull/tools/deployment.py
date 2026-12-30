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
mkdir -p "$TARGET_DIR"
if [ -d "$TARGET_DIR" ]; then
    rm -rf "$PREVIOUS_DIR"
    cp -a "$TARGET_DIR" "$PREVIOUS_DIR"
fi
cp "$PACKAGE_DIR/imx6ull_host" "$TARGET_DIR/imx6ull_host"
cp "$PACKAGE_DIR/config.template.json" "$TARGET_DIR/config.template.json"
cp "$PACKAGE_DIR/manifest.json" "$TARGET_DIR/manifest.json"
chmod 0755 "$TARGET_DIR/imx6ull_host"
"$TARGET_DIR/imx6ull_host" --version
"$TARGET_DIR/imx6ull_host" --build-info
"""

ROLLBACK_SCRIPT = """#!/bin/sh
set -eu
TARGET_DIR=${IMX6ULL_TARGET_DIR:-/opt/dc-servo-lab}
PREVIOUS_DIR="$TARGET_DIR.previous"
if [ ! -d "$PREVIOUS_DIR" ]; then
    echo "没有可回退版本" >&2
    exit 2
fi
rm -rf "$TARGET_DIR"
mv "$PREVIOUS_DIR" "$TARGET_DIR"
"$TARGET_DIR/imx6ull_host" --version
"""


def sha256_file(path: Path) -> str:
    """计算文件 SHA-256。"""

    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def build_manifest(program: Path, config_template: Path, version: str, protocol_version: int,
                   target_abi: str) -> dict:
    """构造部署清单。"""

    return {
        "manifest_version": "1",
        "host_version": version,
        "protocol_version": protocol_version,
        "target_abi": target_abi,
        "created_utc": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "files": [
            {"name": "imx6ull_host", "sha256": sha256_file(program)},
            {"name": "config.template.json", "sha256": sha256_file(config_template)},
        ],
        "service_mode": "read_only_standby",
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
