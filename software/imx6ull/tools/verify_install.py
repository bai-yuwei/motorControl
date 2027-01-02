"""兼容 Python 3.5 的只读目录校验。清单用于检查一致性，不能证明来源。"""

import hashlib
import json
import os
import sys


REQUIRED = frozenset(("imx6ull_host", "config.template.json", "read_only_service.py",
                      "dc_servo_readonly.init.sh", "uart_diagnostic_legacy.py",
                      "verify_install.py", "board_monitor.py", "install.sh", "rollback.sh"))


def check_manifest(manifest: dict, digest_for) -> list:
    """聚合模式、缺件、重复项及哈希错误。只读取已知文件。"""
    if not isinstance(manifest, dict) or not isinstance(manifest.get("files"), list):
        return ["invalid manifest"]
    errors = []
    policy = {"manifest_version": "1", "service_mode": "read_only_standby",
              "service_bind": "127.0.0.1", "service_port": 19090,
              "auto_authorize": False, "auto_run": False}
    for key, expected in policy.items():
        actual = manifest.get(key)
        if type(actual) is not type(expected) or actual != expected:
            errors.append("invalid " + key)
    seen = set()
    for item in manifest["files"]:
        name = item.get("name") if isinstance(item, dict) else None
        if not isinstance(name, str) or name not in REQUIRED or name in seen:
            errors.append("invalid or duplicate entry: " + repr(name))
            continue
        seen.add(name)
        try:
            digest = digest_for(name)
        except OSError as error:
            errors.append("{}: {}".format(name, error))
            continue
        if digest != item.get("sha256"):
            errors.append("SHA256 mismatch: " + name)
    errors.extend("unlisted: " + name for name in sorted(REQUIRED - seen))
    return errors


def verify_directory(directory: str) -> list:
    """检查解包目录或安装目录，拒绝符号链接和非常规文件。"""
    def regular(name):
        path = os.path.join(directory, name)
        if os.path.islink(path) or not os.path.isfile(path):
            raise OSError("missing or non-regular file: " + name)
        return path

    def digest_for(name):
        digest = hashlib.sha256()
        with open(regular(name), "rb") as stream:
            for block in iter(lambda: stream.read(65536), b""):
                digest.update(block)
        return digest.hexdigest()

    with open(regular("manifest.json"), encoding="utf-8") as stream:
        return check_manifest(json.load(stream), digest_for)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: verify_install.py DIRECTORY")
    try:
        issues = verify_directory(sys.argv[1])
    except (OSError, ValueError) as exc:
        sys.exit(str(exc))
    if issues:
        sys.exit("\n".join(issues))
    print("manifest OK")
