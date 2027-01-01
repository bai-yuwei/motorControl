"""由 uart_cross_check.py 注入客户端源码、已对拍的 D29 帧，在 Python 3.5 下执行。"""

import json
import os
import select
import subprocess
import sys
import termios
import time


def receive(master: int, size: int) -> bytes:
    """在两秒内从 PTY 主端读满指定字节数。"""
    data = b""
    deadline = time.monotonic() + 2
    while len(data) < size:
        if not select.select([master], [], [], max(0, deadline - time.monotonic()))[0]:
            raise RuntimeError("未收到预期请求")
        block = os.read(master, size - len(data))
        if not block:
            raise RuntimeError("PTY 断开")
        data += block
    return data


def check_case(command: str, mode: str, expected_rc: int) -> None:
    """为一次 CLI 进程分配独立 PTY，校验请求、退出码、响应和终端恢复。"""
    master, slave = os.openpty()
    child = None
    try:
        path = os.ttyname(slave)
        if not path.startswith("/dev/pts/") or not path[9:].isdigit():
            raise RuntimeError("只允许新建的 PTY")
        original = termios.tcgetattr(slave)
        session = "0x12345679" if mode == "reconnect" else "0x12345678"
        child = subprocess.Popen(
            [sys.executable, "-B", "-", "--device", path, "--session-id", session,
             "--timeout-ms", "200", "--retries", "2", command],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            env=dict(os.environ, PYTHONIOENCODING="utf-8"),
        )
        child.stdin.write(CLIENT.encode("utf-8"))
        child.stdin.close()
        steps = ["hello"]
        if mode in ("drop", "timeout"):
            steps.append("hello")
        if command != "hello" and mode not in ("reject", "timeout"):
            steps.append(command)
        expected = {}
        for index, step in enumerate(steps):
            key = "new_" + step if mode == "reconnect" else step
            request, reply = VECTORS["reject" if mode == "reject" else key]
            data = receive(master, len(request) // 2)
            assert data.hex() == request, (step, data.hex())
            attrs = termios.tcgetattr(slave)
            assert attrs[4:6] == [termios.B115200] * 2
            assert attrs[2] & termios.CSIZE == termios.CS8
            assert not attrs[2] & (termios.PARENB | termios.CSTOPB | termios.CRTSCTS)
            assert not attrs[3] & (termios.ICANON | termios.ECHO)
            if mode == "disconnect" and step == "status":
                os.close(master)
                master = None
                break
            if mode == "timeout" or (mode == "drop" and index == 0):
                continue
            response = bytes.fromhex(reply)
            raw = response
            if mode == "reconnect":
                # 注入同类型、同序号的旧会话响应，故障锁存只能由新会话帧确认。
                os.write(master, bytes.fromhex(VECTORS[step][1]))
            if mode == "noise":
                # 错会话、坏 CRC 和拆开的有效帧连续到达。
                stale = bytes.fromhex(VECTORS["foreign_stop"][1])
                corrupt = raw[:-1] + bytes([raw[-1] ^ 1])
                os.write(master, b"noise" + stale + corrupt + raw[:1])
                time.sleep(0.01)
                raw = raw[1:]
            written = os.write(master, raw)
            assert written == len(raw)
            expected[step] = {"status": response[14], "error": response[15],
                              "body_hex": response[16:-2].hex()}
        rc = child.wait(timeout=3)
        output = child.stdout.read().decode("utf-8")
        assert rc == expected_rc, (rc, output, child.stderr.read())
        if mode == "disconnect":
            error = child.stderr.read().decode("utf-8")
            assert "诊断失败" in error and "Traceback" not in error, error
            print("PASS", path, command, mode, "rc", rc, error.strip())
            return
        if mode != "timeout":
            assert json.loads(output) == expected, output
        else:
            assert "超时" in child.stderr.read().decode("utf-8")
        assert not select.select([master], [], [], 0)[0], "出现未预期的额外请求"
        assert termios.tcgetattr(slave) == original, "终端属性未恢复"
        print("PASS", path, command, mode, "rc", rc, "frames", len(steps), output.strip())
    finally:
        if child is not None:
            if child.poll() is None:
                child.kill()
                child.wait()
            diagnostic = child.stderr.read()
            if diagnostic:
                print(diagnostic.decode("utf-8"), file=sys.stderr)
        os.close(slave)
        if master is not None:
            os.close(master)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("PTY 检查必须启用断言")
    print("Python", sys.version)
    for action in ("hello", "status", "fault", "stop"):
        check_case(action, "normal", 0)
    check_case("version", "unsupported", 1)
    check_case("status", "reject", 1)
    check_case("status", "noise", 0)
    check_case("status", "drop", 0)
    check_case("status", "timeout", 2)
    check_case("status", "disconnect", 2)
    check_case("status", "reconnect", 0)
