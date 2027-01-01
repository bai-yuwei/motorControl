"""协议确认前的 SoC–MCU 二进制伪终端回环。"""

from __future__ import annotations

from dataclasses import dataclass
import struct
from typing import Iterable


SYNC = b"\xA5\x5A"
VERSION = 1
MAX_PAYLOAD = 256
MAX_FRAME = 272
FRAME_TIMEOUT_MS = 100


def crc16(data: bytes) -> int:
    """计算 CRC-16/CCITT-FALSE。"""

    value = 0xFFFF
    for byte in data:
        value ^= byte << 8
        for _ in range(8):
            value = ((value << 1) ^ 0x1021) & 0xFFFF if value & 0x8000 else (value << 1) & 0xFFFF
    return value


@dataclass(frozen=True)
class Frame:
    """协议帧字段。"""

    frame_type: int
    session: int
    sequence: int
    payload: bytes = b""
    version: int = VERSION

    def encode(self) -> bytes:
        """编码为线上字节。"""

        if self.version != VERSION or not 0 <= self.frame_type <= 0xFF:
            raise ValueError("协议版本或帧类型无效")
        if len(self.payload) > MAX_PAYLOAD:
            raise ValueError("载荷超过最大长度")
        body = struct.pack("<BBHII", self.version, self.frame_type, len(self.payload),
                           self.session, self.sequence) + self.payload
        return SYNC + body + struct.pack("<H", crc16(body))


class FrameDecoder:
    """支持拆包、粘包和组帧超时的增量解码器。"""

    def __init__(self) -> None:
        self.buffer = bytearray()
        self.last_byte_ms: int | None = None
        self.sync_errors = 0
        self.crc_errors = 0
        self.length_errors = 0
        self.version_errors = 0
        self.timeouts = 0

    def feed(self, data: bytes, now_ms: int) -> list[Frame]:
        """输入任意长度字节并返回已完成帧。"""

        if self.buffer and self.last_byte_ms is not None and now_ms - self.last_byte_ms > FRAME_TIMEOUT_MS:
            self.buffer.clear()
            self.timeouts += 1
        self.last_byte_ms = now_ms
        self.buffer.extend(data)
        frames: list[Frame] = []
        while True:
            sync_index = self.buffer.find(SYNC)
            if sync_index < 0:
                keep = 1 if self.buffer[-1:] == SYNC[:1] else 0
                self.sync_errors += len(self.buffer) - keep
                self.buffer = self.buffer[-keep:] if keep else bytearray()
                break
            if sync_index:
                self.sync_errors += sync_index
                del self.buffer[:sync_index]
            if len(self.buffer) < 8:
                break
            version = self.buffer[2]
            length = struct.unpack_from("<H", self.buffer, 4)[0]
            if length > MAX_PAYLOAD:
                self.length_errors += 1
                del self.buffer[:2]
                continue
            total = 16 + length
            if len(self.buffer) < total:
                break
            raw = bytes(self.buffer[:total])
            del self.buffer[:total]
            if version != VERSION:
                self.version_errors += 1
                continue
            body = raw[2:-2]
            expected_crc = struct.unpack_from("<H", raw, total - 2)[0]
            if crc16(body) != expected_crc:
                self.crc_errors += 1
                continue
            _, frame_type, payload_length, session, sequence = struct.unpack_from("<BBHII", body)
            frames.append(Frame(frame_type, session, sequence, body[12:12 + payload_length], version))
        return frames


class LoopbackMcu:
    """只实现诊断命令的 MCU 伪端，不执行运动输出。"""

    def __init__(self, boot_id: int = 1, firmware_id: int = 1) -> None:
        self.boot_id = boot_id
        self.firmware_id = firmware_id
        self.session = 0
        self.expected_sequence = 0
        self.last_request: Frame | None = None
        self.last_response: Frame | None = None
        self.state = 2

    @staticmethod
    def _response(request: Frame, status: int, error: int, body: bytes = b"") -> Frame:
        return Frame(request.frame_type | 0x80, request.session, request.sequence,
                     bytes((status, error)) + body)

    def handle(self, request: Frame) -> Frame:
        """处理一个已通过帧校验的请求。"""

        if request.frame_type == 0x01:
            if request.payload and len(request.payload) != 12:
                return self._response(request, 1, 1)
            self.session = request.session
            self.expected_sequence = (request.sequence + 1) & 0xFFFFFFFF
            self.last_request = request
            body = struct.pack("<BIHHII", VERSION, 0, 250, MAX_PAYLOAD,
                               self.boot_id, self.firmware_id)
            response = self._response(request, 0, 0, body)
            self.last_response = response
            return response
        if request.session != self.session or request.session == 0:
            return self._response(request, 1, 2)
        if self.last_request == request and self.last_response is not None:
            return self.last_response
        if request.frame_type == 0x03:
            self.state = 2
            response = self._response(request, 0, 0, struct.pack("<HHH", self.state, 0, 0))
            self.last_request = request
            self.last_response = response
            return response
        if request.sequence != self.expected_sequence:
            return self._response(request, 1, 3, struct.pack("<I", self.expected_sequence))
        self.expected_sequence = (self.expected_sequence + 1) & 0xFFFFFFFF
        self.last_request = request
        if request.frame_type == 0x02:
            body = bytearray(36)
            body[0] = self.state
            response = self._response(request, 0, 0, bytes(body))
        elif request.frame_type == 0x04:
            response = self._response(request, 0, 0, bytes(24))
        elif request.frame_type == 0x05:
            # 产品标识占满 8 字节，未提供的版本、配置和摘要补零。
            body = struct.pack("<8s4xI16x", b"dc-servo", self.firmware_id)
            response = self._response(request, 0, 0, body)
        elif request.frame_type == 0x06:
            response = self._response(request, 0, 0)
        else:
            response = self._response(request, 1, 4)
        self.last_response = response
        return response


def loopback_exchange(mcu: LoopbackMcu, encoded: bytes, chunks: Iterable[bytes]) -> bytes:
    """通过分段字节流完成一次伪终端交换。"""

    decoder = FrameDecoder()
    responses = bytearray()
    now_ms = 0
    for chunk in chunks:
        for frame in decoder.feed(chunk, now_ms):
            responses.extend(mcu.handle(frame).encode())
        now_ms += 1
    return bytes(responses)
