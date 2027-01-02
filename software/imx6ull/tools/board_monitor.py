"""通过标准输入在板端 Python 3.5 运行，只读采样常驻服务及文件系统。"""

import argparse
import json
import os
import sys
import time


def parse_stat(line: str) -> tuple:
    """从 Linux 进程 stat 取启动拍号和用户态加内核态 CPU 拍数。"""
    fields = line.rsplit(")", 1)[1].split()  # 首项为第 3 字段 state。
    return int(fields[19]), int(fields[11]) + int(fields[12])


def cpu_percent(before: dict, after: dict, hz: int) -> float:
    """按单核计算区间 CPU 百分比，跨进程和无效区间拒绝比较。"""
    elapsed = after["monotonic_s"] - before["monotonic_s"]
    ticks = after["cpu_ticks"] - before["cpu_ticks"]
    if (before["pid"] != after["pid"] or before["start_ticks"] != after["start_ticks"]
            or elapsed <= 0 or ticks < 0 or hz <= 0):
        raise ValueError("进程已变更或采样区间无效")
    return 100.0 * ticks / (hz * elapsed)


def _available(directory: str) -> int:
    info = os.statvfs(directory)
    return info.f_bavail * info.f_frsize


def snapshot() -> dict:
    """检查 PID 对应的脚本，并采集 RSS、线程、描述符、日志和分区余量。"""
    with open("/var/run/dc-servo-readonly.pid") as stream:
        pid = int(stream.read())
    base = "/proc/{}/".format(pid)
    with open(base + "cmdline", "rb") as stream:
        if b"/opt/dc-servo-lab/read_only_service.py" not in stream.read().split(b"\0"):
            raise ValueError("PID 与只读服务不符")
    with open(base + "stat") as stream:
        start, cpu = parse_stat(stream.read())
    now = time.monotonic()
    with open(base + "status") as stream:
        status = dict(line.split(":", 1) for line in stream if ":" in line)
    with open("/proc/meminfo") as stream:
        available = next(int(line.split()[1]) for line in stream if line.startswith("MemAvailable:"))
    return dict(pid=pid, start_ticks=start, cpu_ticks=cpu, monotonic_s=now,
                rss_kib=int(status["VmRSS"].split()[0]), threads=int(status["Threads"]),
                fds=len(os.listdir(base + "fd")), available_kib=available,
                opt_free_bytes=_available("/opt"), log_free_bytes=_available("/var/log"),
                log_bytes=os.stat("/var/log/dc-servo-readonly.log").st_size)


def main() -> int:
    """逐行输出采样 JSON，首样本无区间 CPU 值。"""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--count", type=int, default=2)
    parser.add_argument("--interval", type=float, default=1.0)
    args = parser.parse_args()
    if not 1 <= args.count <= 3601 or not 0.1 <= args.interval <= 60:
        parser.error("采样数应为 1 至 3601，间隔应为 0.1 至 60 秒")
    hz = os.sysconf("SC_CLK_TCK")
    previous = None
    for index in range(args.count):
        if index:
            time.sleep(args.interval)
        current = snapshot()
        if previous is not None:
            current["cpu_percent"] = cpu_percent(previous, current, hz)
        print(json.dumps(current, sort_keys=True), flush=True)
        previous = current
    return 0


if __name__ == "__main__":
    sys.exit(main())
