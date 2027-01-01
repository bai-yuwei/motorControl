"""在临时目录独立核对 C 采集记录的二进制、CSV、元数据和回放结果。"""

import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import zlib

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from batch_replay import compare_batches, read_csv
from export_index import create_export_index, verify_export_index


def check_log(program: Path, aborted: bool) -> None:
    """按当前小端 PC 结构体布局验证，含一字节填充，不定义外部传输格式。"""
    option = "--abort-fixture" if aborted else "--complete-fixture"
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        subprocess.run([str(program), option], cwd=root, timeout=10, check=True)
        meta = json.loads((root / "metadata.json").read_text(encoding="utf-8"))
        binary = (root / "raw.bin").read_bytes()
        rows = read_csv(root / "samples.csv")
        count = 67 if aborted else 130
        assert meta["expected_samples"] == 130
        assert meta["state"] == (3 if aborted else 2)
        assert meta["end_reason"] == ("link_lost" if aborted else "finished")
        assert len(rows) == meta["received_samples"] == count
        assert meta["raw_crc32"] == zlib.crc32(binary)
        fields = ["mcu_tick", "mcu_time_us", "reference", "feedback", "kernel_output",
                  "applied_output", "state", "fault", "sample_age_us", "jitter_us", "execution_us"]
        records = struct.iter_unpack("<IIffffBxHIiI", binary)
        reference = []
        for index, (record, row) in enumerate(zip(records, rows, strict=True)):
            assert record[0] == (0xffffffc0 + index) & 0xffffffff
            assert record[1] == 1000 * index
            assert record[9] == index % 5 - 2
            # CSV 小数按 float32 回读后，逐位比较包括有符号零在内的浮点数。
            for name, value in zip(fields, record, strict=True):
                if isinstance(value, float):
                    assert struct.pack("<f", float(row[name])) == struct.pack("<f", value)
                else:
                    assert int(row[name]) == value
            reference.append({"tick": str(record[0]), "feedback": str(record[3])})
        create_export_index(root)
        assert verify_export_index(root)["package_state"] == meta["state"]
        if not aborted:
            report = compare_batches(reference, rows, ["feedback"], 64, 1e-7, 1e-7)
            assert report["passed"] and report["batches"] == 3, report
            rows[65]["feedback"] = "999"
            failed = compare_batches(reference, rows, ["feedback"], 64, 1e-7, 1e-7)
            assert not failed["passed"] and failed["first_failure"]["tick"] == "1"
        print(option, count, "CRC32", hex(meta["raw_crc32"]), "PASS")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("回放检查必须启用断言")
    for interrupted in (False, True):
        check_log(Path(sys.argv[1]).resolve(), interrupted)
