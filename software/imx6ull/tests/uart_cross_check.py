"""PC 上用 Python 请求驱动 F411 模拟寄存器，逐字节对拍 D29 响应。"""

import argparse
from pathlib import Path
import subprocess
import sys

TOOLS = Path(__file__).resolve().parents[1] / "tools"
sys.path.insert(0, str(TOOLS))

from pseudo_terminal import Frame
from uart_diagnostic_legacy import encode_frame


SESSION = 0x12345678
HELLO = bytes.fromhex("a5 5a 01 01 00 00 78 56 34 12 00 00 00 00 55 d3")
READY = bytes.fromhex("01 00 78 56 34 12 00 00 00 00")
FAULT = bytes.fromhex("02 03 40 30 20 10")


def check_peer(peer: Path) -> dict[str, tuple[str, str]]:
    """比较固定字段、CRC、序号、会话和模拟关断写入，保留实得帧供 PTY 重放。"""
    inputs = []
    expected = []

    def check(name, command, sequence, payload, *, session=SESSION, stop=False):
        request = encode_frame(command, session, sequence)
        inputs.append(request.hex())
        reply = Frame(command | 0x80, session, sequence, payload).encode()
        expected.append((name, request, reply, stop))

    # 每次调用板端 CLI 都会重新握手，后续命令的序号从 1 开始。
    for name, command, payload in [
        ("status", 2, b"\0\0" + READY),
        ("version", 5, b"\1\4"),
        ("fault", 4, b"\0\0\1\0" + bytes(4)),
        ("stop", 3, b"\0\0"),
    ]:
        check("hello", 1, 0, b"\0\0\1")
        check(name, command, 1, payload, stop=command == 3)

    check("repeat_stop", 3, 1, b"\0\0", stop=True)
    check("foreign_stop", 3, 2, b"\1\2", session=7)
    check("old_status", 2, 1, b"\1\3")
    check("zero_session", 1, 0, b"\1\1", session=0)
    bad = bytearray(encode_frame(2, SESSION, 2))
    bad[-1] ^= 1
    inputs.append(bad.hex())
    expected.append(("bad_crc", bad, b"", False))
    check("after_crc", 2, 2, b"\0\0" + READY)
    check("wrap_hello", 1, 0xffffffff, b"\0\0\1")
    check("wrap_status", 2, 0, b"\0\0" + READY)
    inputs.append("fault")
    check("fault_stop", 3, 1, b"\0\0", stop=True)
    check("latched", 4, 2, b"\0\0" + FAULT)
    check("new_hello", 1, 0, b"\0\0\1", session=SESSION + 1)
    check("new_status", 2, 1, b"\0\0\2\3\x78\x56\x34\x12\x40\x30\x20\x10", session=SESSION + 1)
    check("expired_status", 2, 3, b"\1\2")

    result = subprocess.run([str(peer), *inputs], check=True, capture_output=True,
                            text=True, timeout=10)
    vectors = {}
    for (name, request, reply, stop), line in zip(expected, result.stdout.splitlines(), strict=True):
        off, data = line.split(" ", 1)
        if bytes.fromhex(data) != reply or off != str(int(stop)):
            raise AssertionError(f"{name}: {request.hex()} -> {line}, want {int(stop)} {reply.hex()}")
        vectors[name] = request.hex(), data
        print(name, request.hex(), data or "-", "off=" + off)
    if vectors["hello"][0] != HELLO.hex():
        raise AssertionError("握手与固定向量不符")
    print("D29 PASS", len(expected))
    return vectors


def check_board(vectors: dict[str, tuple[str, str]]) -> None:
    """显式选择 SSH 时通过标准输入运行 PTY 测试，无远端文件安装。"""
    client = (TOOLS / "uart_diagnostic_legacy.py").read_text(encoding="utf-8")
    test = Path(__file__).with_name("uart_pty_check.py").read_text(encoding="utf-8")
    vectors["reject"] = vectors["hello"][0], Frame(0x81, SESSION, 0, b"\1\1").encode().hex()
    script = f"CLIENT = {ascii(client)}\nVECTORS = {ascii(vectors)}\n{test}"
    subprocess.run(
        ["ssh", "-T", "-o", "BatchMode=yes", "-o", "StrictHostKeyChecking=yes",
         "atk-imx6u", "PYTHONIOENCODING=utf-8 python3 -B -"],
        input=script.encode("utf-8"), timeout=45, check=True,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("peer", type=Path)
    parser.add_argument("--ssh-pty", action="store_true", help="追加 atk-imx6u 内存 PTY 检查")
    args = parser.parse_args()
    frames = check_peer(args.peer.resolve())
    if args.ssh_pty:
        sys.stdout.flush()
        check_board(frames)
