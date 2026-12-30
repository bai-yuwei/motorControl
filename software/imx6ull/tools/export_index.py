"""生成和校验试验包导出索引。"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path


def sha256_file(path: Path) -> str:
    """计算文件 SHA-256。"""

    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def create_export_index(package_dir: Path, output_name: str = "index.json") -> dict:
    """扫描试验包并原子写入索引。"""

    files = []
    for path in sorted(package_dir.rglob("*")):
        if not path.is_file() or path.name == output_name:
            continue
        relative = path.relative_to(package_dir).as_posix()
        files.append({"name": relative, "size": path.stat().st_size, "sha256": sha256_file(path)})
    metadata_path = package_dir / "metadata.json"
    metadata = {}
    if metadata_path.exists():
        with metadata_path.open("r", encoding="utf-8") as stream:
            value = json.load(stream)
        if isinstance(value, dict):
            metadata = {key: value[key] for key in ("run_id", "state", "parameter_version",
                                                     "scenario_version") if key in value}
    index = {"index_version": "1", "package_state": metadata.get("state", "unknown"),
             "metadata": metadata, "files": files}
    temporary = package_dir / f".{output_name}.tmp"
    temporary.write_text(json.dumps(index, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(package_dir / output_name)
    return index


def verify_export_index(package_dir: Path, index_name: str = "index.json") -> dict:
    """校验索引中的文件存在、大小和哈希。"""

    index_path = package_dir / index_name
    with index_path.open("r", encoding="utf-8") as stream:
        index = json.load(stream)
    for item in index.get("files", []):
        name = item.get("name")
        relative = Path(name) if isinstance(name, str) else Path(".")
        if not isinstance(name, str) or relative.is_absolute() or ".." in relative.parts:
            raise ValueError(f"索引路径非法: {name}")
        path = package_dir / name
        if not path.is_file():
            raise ValueError(f"索引文件缺失: {name}")
        if path.stat().st_size != item.get("size") or sha256_file(path) != item.get("sha256"):
            raise ValueError(f"索引文件校验失败: {name}")
    return index


def main() -> int:
    parser = argparse.ArgumentParser(description="生成或校验试验包导出索引")
    parser.add_argument("package", type=Path)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    result = verify_export_index(args.package) if args.verify else create_export_index(args.package)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
