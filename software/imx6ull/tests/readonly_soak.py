"""在 PC 独立回环端口持续查询只读服务，检查断开后会话回收及重连。"""

import argparse
import json
from pathlib import Path
import socket
import sys
from threading import Thread
import time
from typing import BinaryIO

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from read_only_service import ReadOnlyServer, ReadOnlyServiceState


def exchange(stream: BinaryIO, request: dict) -> dict:
    """发送一行请求并读取一行有界响应。"""
    stream.write(json.dumps(request).encode("utf-8") + b"\n")
    stream.flush()
    return json.loads(stream.readline(4097))


def run_soak(seconds: float, per_connection: int = 100) -> dict:
    """按 100 Hz 目标速率轮询，至少做两轮连接。统计单次 STATUS 往返耗时。"""
    service = ReadOnlyServiceState("offline")
    samples = []
    cycles = 0
    previous = None
    with ReadOnlyServer(("127.0.0.1", 0), service) as server:
        worker = Thread(target=server.serve_forever, args=(0.02,), daemon=True)
        worker.start()
        start = time.monotonic()
        cpu_start = time.process_time()
        try:
            while cycles < 2 or time.monotonic() - start < seconds:
                with socket.create_connection(server.server_address, timeout=3) as sock, \
                        sock.makefile("rwb") as stream:
                    login = exchange(stream, {"command": "CONNECT", "client_id": "soak"})
                    if not login.get("ok"):
                        raise RuntimeError("客户端重连失败")
                    base = {"command": "STATUS", "client_id": "soak", "token": login["token"]}
                    if previous is not None:
                        stale = exchange(stream, dict(base, token=previous, request_id="old"))
                        if stale.get("error") != "AUTH_REQUIRED":
                            raise RuntimeError("旧令牌仍有效")
                    previous = login["token"]
                    for index in range(per_connection):
                        t0 = time.monotonic()
                        reply = exchange(stream, dict(base, request_id=str(index)))
                        samples.append((time.monotonic() - t0) * 1000)
                        if reply != {"ok": True, "serial_enabled": False, "controller": None,
                                     "state": "read_only_standby"}:
                            raise RuntimeError("只读状态异常")
                        time.sleep(max(0, start + len(samples) / 100 - time.monotonic()))
                    sock.shutdown(socket.SHUT_WR)
                    if stream.read(1) or service.clients:
                        raise RuntimeError("客户端断开后仍有响应或残留会话")
                cycles += 1
        finally:
            server.shutdown()
            worker.join()
    samples.sort()
    return {"elapsed_s": time.monotonic() - start, "cpu_s": time.process_time() - cpu_start,
            "connections": cycles, "queries": len(samples), "remaining_clients": len(service.clients),
            "p99_ms": samples[(99 * len(samples) - 1) // 100], "max_ms": samples[-1]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seconds", type=int, default=180)
    args = parser.parse_args()
    if args.seconds <= 0:
        parser.error("持续时间必须为正")
    print(json.dumps(run_soak(args.seconds), indent=2))
