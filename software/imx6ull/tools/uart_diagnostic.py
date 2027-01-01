"""i.MX6ULL 只读 UART 诊断命令行。

该工具只发送协议草案中的握手、版本、状态、故障和 STOP 命令。它不会自动授权、
运行场景或生成逐拍 PWM。真实设备使用前仍须完成板卡针序、电平、协议和安全授权检查。
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
import time

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parent))

from uart_session import PosixSerialEndpoint, SessionResponse, UartSessionClient, new_session_id


COMMANDS = {
    "status": 0x02,
    "stop": 0x03,
    "fault": 0x04,
    "version": 0x05,
}


def response_to_dict(response: SessionResponse) -> dict[str, object]:
    """将会话响应转换为可审计的 JSON 对象。"""

    return {
        "type": response.frame.frame_type,
        "session": response.frame.session,
        "sequence": response.frame.sequence,
        "status": response.status,
        "error": response.error,
        "body_hex": response.body.hex(),
    }


def run(device: str, command: str, *, baudrate: int, timeout_ms: int,
        retries: int, session_id: int | None) -> dict[str, object]:
    """打开指定 POSIX 串口并执行一次诊断命令。"""

    selected_session = new_session_id() if session_id is None else session_id
    with PosixSerialEndpoint(device, baudrate=baudrate) as endpoint:
        client = UartSessionClient(endpoint, selected_session,
                                   response_timeout_ms=timeout_ms, retries=retries)
        hello = client.hello()
        result: dict[str, object] = {"hello": response_to_dict(hello)}
        if client.connected and command != "hello":
            response = client.request(COMMANDS[command])
            result[command] = response_to_dict(response)
        result["state"] = client.state.value
        result["transport"] = client.transport.stats.__dict__.copy()
        result["timestamp_ms"] = int(time.time() * 1000)
        return result


def main() -> int:
    parser = argparse.ArgumentParser(description="i.MX6ULL 只读 UART 诊断")
    parser.add_argument("--device", required=True, help="POSIX 串口设备，例如 /dev/ttymxc2")
    parser.add_argument("command", choices=("hello", *COMMANDS), help="诊断命令")
    parser.add_argument("--baudrate", type=int, default=115200)
    parser.add_argument("--timeout-ms", type=int, default=100)
    parser.add_argument("--retries", type=int, default=3)
    parser.add_argument("--session-id", type=lambda value: int(value, 0))
    args = parser.parse_args()
    try:
        result = run(args.device, args.command, baudrate=args.baudrate,
                     timeout_ms=args.timeout_ms, retries=args.retries, session_id=args.session_id)
    except (OSError, RuntimeError, ValueError) as error:
        parser.error(str(error))
    print(json.dumps(result, ensure_ascii=False, indent=2))
    reply = result.get(args.command, result["hello"])
    return 1 if reply["status"] or reply["error"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
