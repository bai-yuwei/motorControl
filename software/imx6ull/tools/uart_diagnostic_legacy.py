"""兼容板端 Python 3.5 的只读 UART 诊断工具。

该脚本只实现协议草案中的 HELLO、GET_STATUS、STOP、READ_FAULT 和 GET_VERSION。
它不会自动授权或运行场景，真实 UART 使用前仍须完成电平、针序和协议核对。
"""

from __future__ import print_function

import argparse
import json
import os
import select
import struct
import sys
import time


SYNC = b"\xA5\x5A"
VERSION = 1
MAX_PAYLOAD = 256
FRAME_TIMEOUT_MS = 100
COMMANDS = {
    "status": 0x02,
    "stop": 0x03,
    "fault": 0x04,
    "version": 0x05,
}
BAUD_RATES = {
    9600: "B9600",
    19200: "B19200",
    38400: "B38400",
    57600: "B57600",
    115200: "B115200",
}


def crc16(data):
    """计算 CRC-16/CCITT-FALSE。"""

    value = 0xFFFF
    for byte in bytearray(data):
        value ^= byte << 8
        for unused in range(8):
            if value & 0x8000:
                value = ((value << 1) ^ 0x1021) & 0xFFFF
            else:
                value = (value << 1) & 0xFFFF
    return value


def encode_frame(frame_type, session, sequence, payload=b""):
    """编码一帧协议数据。"""

    if len(payload) > MAX_PAYLOAD:
        raise ValueError("载荷超过最大长度")
    body = struct.pack("<BBHII", VERSION, frame_type, len(payload), session, sequence)
    body += payload
    return SYNC + body + struct.pack("<H", crc16(body))


def configure_serial(fd, baudrate):
    """将文件描述符配置为 raw 8N1 并返回原始属性。"""

    if os.name != "posix":
        raise RuntimeError("该端点只支持 POSIX 串口")
    import termios

    if baudrate not in BAUD_RATES:
        raise ValueError("不支持的波特率")
    try:
        original = termios.tcgetattr(fd)
    except termios.error as error:
        raise RuntimeError("UART 属性读取失败: {0}".format(error))
    # 分离控制字符数组，保留原始属性供退出时恢复。
    attrs = original[:]
    attrs[6] = original[6][:]
    attrs[0] = 0
    attrs[1] = 0
    attrs[2] &= ~(termios.CSIZE | termios.PARENB | termios.CSTOPB |
                  getattr(termios, "CRTSCTS", 0))
    attrs[2] |= termios.CS8 | termios.CREAD | termios.CLOCAL
    attrs[3] = 0
    attrs[6][termios.VMIN] = 1
    attrs[6][termios.VTIME] = 0
    speed = getattr(termios, BAUD_RATES[baudrate])
    attrs[4] = speed
    attrs[5] = speed
    try:
        termios.tcsetattr(fd, termios.TCSANOW, attrs)
    except termios.error as error:
        raise RuntimeError("UART 配置失败: {0}".format(error))
    return original


def write_all(fd, data, timeout_ms):
    """在限定时间内写完一帧。"""

    offset = 0
    deadline = time.monotonic() + timeout_ms / 1000.0
    while offset < len(data):
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise RuntimeError("UART 写入超时")
        _, writable, _ = select.select([], [fd], [], remaining)
        if not writable:
            raise RuntimeError("UART 写入超时")
        written = os.write(fd, data[offset:])
        if written <= 0:
            raise RuntimeError("UART 写入失败")
        offset += written


def read_response(fd, expected_type, session, sequence, timeout_ms):
    """读取并校验一帧匹配的响应。"""

    buffer = bytearray()
    deadline = time.monotonic() + timeout_ms / 1000.0
    while time.monotonic() < deadline:
        remaining = deadline - time.monotonic()
        readable, _, _ = select.select([fd], [], [], max(0.001, remaining))
        if not readable:
            continue
        data = os.read(fd, 512)
        if not data:
            raise RuntimeError("UART 已断开")
        buffer.extend(data)
        while True:
            sync_index = buffer.find(SYNC)
            if sync_index < 0:
                if buffer[-1:] == SYNC[:1]:
                    buffer[:] = buffer[-1:]
                else:
                    buffer.clear()
                break
            if sync_index:
                del buffer[:sync_index]
            if len(buffer) < 8:
                break
            length = struct.unpack_from("<H", buffer, 4)[0]
            if length > MAX_PAYLOAD:
                del buffer[:2]
                continue
            total = 16 + length
            if len(buffer) < total:
                break
            raw = bytes(buffer[:total])
            del buffer[:total]
            body = raw[2:-2]
            expected_crc = struct.unpack_from("<H", raw, total - 2)[0]
            if raw[2] != VERSION or crc16(body) != expected_crc:
                continue
            _, frame_type, payload_length, frame_session, frame_sequence = struct.unpack(
                "<BBHII", body[:12]
            )
            if (frame_type != expected_type or frame_session != session or
                    frame_sequence != sequence):
                continue
            payload = body[12:12 + payload_length]
            if len(payload) < 2:
                raise RuntimeError("响应缺少 status/error")
            return payload[0], payload[1], payload[2:]
    raise TimeoutError("UART 响应超时")


def exchange(fd, frame_type, session, sequence, payload=b"", timeout_ms=100, retries=3):
    """发送请求并读取匹配响应。"""

    encoded = encode_frame(frame_type, session, sequence, payload)
    for unused in range(retries):
        write_all(fd, encoded, timeout_ms)
        try:
            return read_response(fd, frame_type | 0x80, session, sequence, timeout_ms)
        except TimeoutError:
            if unused + 1 == retries:
                raise
    raise RuntimeError("UART 请求失败")


def run(device, command, baudrate, timeout_ms, retries, session_id):
    """打开串口并执行一次诊断请求。"""

    fd = os.open(device, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
    original = None
    try:
        original = configure_serial(fd, baudrate)
        hello_status, hello_error, hello_body = exchange(
            fd, 0x01, session_id, 0, timeout_ms=timeout_ms, retries=retries
        )
        result = {
            "hello": {"status": hello_status, "error": hello_error,
                      "body_hex": hello_body.hex()},
        }
        if (hello_status, hello_error) == (0, 0) and command != "hello":
            status, error, body = exchange(
                fd, COMMANDS[command], session_id, 1,
                timeout_ms=timeout_ms, retries=retries
            )
            result[command] = {"status": status, "error": error, "body_hex": body.hex()}
        return result
    finally:
        try:
            if original is not None:
                import termios
                failed = sys.exc_info()[0] is not None
                try:
                    termios.tcsetattr(fd, termios.TCSANOW, original)
                except termios.error as error:
                    # 拔出后恢复属性也会失败，保留最先发生的通信错误。
                    if not failed:
                        raise RuntimeError("UART 属性恢复失败: {0}".format(error))
        finally:
            os.close(fd)


def main():
    parser = argparse.ArgumentParser(description="i.MX6ULL Python 3.5 UART 诊断")
    parser.add_argument("--device", required=True, help="POSIX 串口设备，例如 /dev/ttymxc2")
    parser.add_argument("command", choices=("hello", "status", "stop", "fault", "version"))
    parser.add_argument("--baudrate", type=int, default=115200)
    parser.add_argument("--timeout-ms", type=int, default=100)
    parser.add_argument("--retries", type=int, default=3)
    parser.add_argument("--session-id", type=lambda value: int(value, 0))
    args = parser.parse_args()
    session_id = args.session_id
    if session_id is None:
        session_id = int(time.time() * 1000) & 0xFFFFFFFF
        if session_id == 0:
            session_id = 1
    try:
        result = run(args.device, args.command, args.baudrate, args.timeout_ms,
                     args.retries, session_id)
    except (OSError, RuntimeError, ValueError) as error:
        print("诊断失败: {0}".format(error), file=sys.stderr)
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 1 if any(item["status"] or item["error"] for item in result.values()) else 0


if __name__ == "__main__":
    sys.exit(main())
