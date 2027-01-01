"""SoC 侧诊断 UART 会话客户端。

该模块只依赖一个注入的字节端点，便于在 PC 上用伪终端测试。真实设备端点
必须由上层在完成板卡针序、电平和协议放行后提供，模块本身不会枚举或打开串口。
首版只允许协议草案中的诊断命令，运动和参数命令会被本地拒绝。
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from enum import Enum, IntEnum
import os
import select
import time
from typing import Any, Callable, Deque, Optional, Protocol

try:
    import termios
    import tty
except ImportError:  # pragma: no cover - Windows 只运行离线测试
    termios = None
    tty = None

from pseudo_terminal import Frame, FrameDecoder


class ByteEndpoint(Protocol):
    """提供部分写入和带超时读取的字节端点。"""

    def write(self, data: bytes) -> int:
        """写入一部分或全部数据并返回写入字节数。"""

    def read(self, max_bytes: int, timeout_ms: int) -> bytes:
        """读取最多 max_bytes 字节，超时返回空字节串。"""


class PosixSerialEndpoint:
    """通过 POSIX 文件描述符提供非阻塞串口字节端点。"""

    _BAUD_RATES = {
        9600: "B9600",
        19200: "B19200",
        38400: "B38400",
        57600: "B57600",
        115200: "B115200",
    }

    def __init__(self, path: str, *, baudrate: int = 115200) -> None:
        if os.name != "posix" or termios is None or tty is None:
            raise RuntimeError("POSIX 串口端点只能在 Linux 或其他 POSIX 系统使用")
        if baudrate not in self._BAUD_RATES:
            raise ValueError("不支持的波特率")
        self._fd = os.open(path, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
        self._close_fd = True
        self._socket = None
        self._original_attrs = termios.tcgetattr(self._fd)
        try:
            tty.setraw(self._fd)
            attrs = termios.tcgetattr(self._fd)
            speed = getattr(termios, self._BAUD_RATES[baudrate])
            attrs[4] = speed
            attrs[5] = speed
            termios.tcsetattr(self._fd, termios.TCSANOW, attrs)
        except BaseException:
            os.close(self._fd)
            raise

    @classmethod
    def from_fd(cls, fd: int, *, close_fd: bool = True) -> "PosixSerialEndpoint":
        """从已打开的文件描述符创建端点，供测试或上层托管生命周期使用。"""

        instance = object.__new__(cls)
        instance._fd = fd
        instance._close_fd = close_fd
        instance._original_attrs = None
        instance._socket = None
        return instance

    @classmethod
    def from_socket(cls, sock: Any, *, close_socket: bool = True) -> "PosixSerialEndpoint":
        """从 socket 字节端点创建实例，供跨平台离线测试使用。"""

        instance = object.__new__(cls)
        instance._fd = sock.fileno()
        instance._close_fd = False
        instance._original_attrs = None
        instance._socket = sock
        instance._close_socket = close_socket
        return instance

    def write(self, data: bytes) -> int:
        """尝试写入一段字节，暂时不可写时返回 0。"""

        try:
            if self._socket is not None:
                return self._socket.send(data)
            return os.write(self._fd, data)
        except BlockingIOError:
            return 0

    def read(self, max_bytes: int, timeout_ms: int) -> bytes:
        """在超时内读取一段字节，超时返回空字节串。"""

        if max_bytes <= 0 or timeout_ms < 0:
            raise ValueError("读取上限必须为正，超时不能为负")
        source = self._socket if self._socket is not None else self._fd
        readable, _, _ = select.select([source], [], [], timeout_ms / 1000.0)
        if not readable:
            return b""
        try:
            data = (self._socket.recv(max_bytes) if self._socket is not None
                    else os.read(self._fd, max_bytes))
        except BlockingIOError:
            return b""
        if not data:
            raise ConnectionError("UART 端点已断开")
        return data

    def close(self) -> None:
        """恢复串口属性并关闭文件描述符。"""

        if getattr(self, "_fd", -1) < 0:
            return
        try:
            if self._original_attrs is not None and termios is not None:
                termios.tcsetattr(self._fd, termios.TCSANOW, self._original_attrs)
        finally:
            if self._socket is not None:
                if self._close_socket:
                    self._socket.close()
            elif self._close_fd:
                os.close(self._fd)
            self._fd = -1

    def __enter__(self) -> "PosixSerialEndpoint":
        return self

    def __exit__(self, exc_type: object, exc_value: object, traceback: object) -> None:
        self.close()


class UartSessionError(RuntimeError):
    """会话或端点操作失败。"""


class UartTimeout(UartSessionError):
    """在重试次数耗尽后未收到匹配响应。"""


class UartProtocolError(UartSessionError):
    """端点返回了与请求不匹配的响应。"""


class ClientState(Enum):
    """主机侧会话状态。"""

    DISCONNECTED = "disconnected"
    STANDBY = "standby"
    AUTHORIZED = "authorized"
    FAULT = "fault"


class FlushResult(IntEnum):
    """一次非阻塞发送尝试的结果。"""

    DONE = 0
    PARTIAL = 1
    WOULD_BLOCK = 2
    ERROR = -1


@dataclass
class TransportStats:
    """传输层计数器。"""

    tx_queued_frames: int = 0
    tx_sent_frames: int = 0
    tx_bytes: int = 0
    partial_writes: int = 0
    would_block: int = 0
    write_errors: int = 0
    read_errors: int = 0
    rx_bytes: int = 0
    rx_frames: int = 0
    bad_sync: int = 0
    crc_errors: int = 0
    length_errors: int = 0
    version_errors: int = 0
    timeouts: int = 0
    stale_frames: int = 0


@dataclass(frozen=True)
class SessionEvent:
    """会话状态变化事件。"""

    code: str
    time_ms: int
    previous_state: ClientState
    state: ClientState


@dataclass
class _TxItem:
    """发送队列中的一个帧。"""

    encoded: bytes
    offset: int = 0


class NonBlockingTransport:
    """提供有界发送队列和增量接收统计。"""

    def __init__(self, endpoint: ByteEndpoint, *, max_queued_frames: int = 64) -> None:
        if max_queued_frames <= 0:
            raise ValueError("max_queued_frames 必须为正")
        self.endpoint = endpoint
        self.max_queued_frames = max_queued_frames
        self._tx: Deque[_TxItem] = deque()
        self.decoder = FrameDecoder()
        self.stats = TransportStats()

    @property
    def pending_frames(self) -> int:
        """返回待发送帧数。"""

        return len(self._tx)

    def enqueue(self, frame: Frame, *, priority: bool = False) -> int:
        """编码并排入帧，priority=True 时插入队首。"""

        if len(self._tx) >= self.max_queued_frames:
            return -1
        item = _TxItem(frame.encode())
        if priority:
            self._tx.appendleft(item)
        else:
            self._tx.append(item)
        self.stats.tx_queued_frames += 1
        return 0

    def flush(self) -> FlushResult:
        """尝试写出当前帧的一段，绝不等待端点变为可写。"""

        if not self._tx:
            return FlushResult.DONE
        item = self._tx[0]
        remaining = item.encoded[item.offset:]
        try:
            written = self.endpoint.write(remaining)
        except OSError:
            self.stats.write_errors += 1
            return FlushResult.ERROR
        if not isinstance(written, int) or written < 0 or written > len(remaining):
            self.stats.write_errors += 1
            return FlushResult.ERROR
        if written == 0:
            self.stats.would_block += 1
            return FlushResult.WOULD_BLOCK
        item.offset += written
        self.stats.tx_bytes += written
        if item.offset < len(item.encoded):
            self.stats.partial_writes += 1
            return FlushResult.PARTIAL
        self._tx.popleft()
        self.stats.tx_sent_frames += 1
        return FlushResult.DONE if not self._tx else FlushResult.PARTIAL

    def clear(self) -> None:
        """丢弃待发送帧和接收半帧，保留累计统计。"""

        self._tx.clear()
        self.decoder = FrameDecoder()

    def poll(self, timeout_ms: int, *, now_ms: int, max_bytes: int = 512) -> list[Frame]:
        """读取一段字节并返回完整帧，同时更新异常统计。"""

        before = (self.decoder.crc_errors, self.decoder.length_errors,
                  self.decoder.version_errors, self.decoder.timeouts,
                  getattr(self.decoder, "sync_errors", 0))
        try:
            data = self.endpoint.read(max_bytes, timeout_ms)
        except OSError:
            self.stats.read_errors += 1
            return []
        self.stats.rx_bytes += len(data)
        frames = self.decoder.feed(data, now_ms)
        after = (self.decoder.crc_errors, self.decoder.length_errors,
                 self.decoder.version_errors, self.decoder.timeouts,
                 getattr(self.decoder, "sync_errors", 0))
        self.stats.crc_errors += after[0] - before[0]
        self.stats.length_errors += after[1] - before[1]
        self.stats.version_errors += after[2] - before[2]
        self.stats.timeouts += after[3] - before[3]
        self.stats.bad_sync += after[4] - before[4]
        self.stats.rx_frames += len(frames)
        return frames


@dataclass(frozen=True)
class SessionResponse:
    """解码后的公共响应字段。"""

    frame: Frame
    status: int
    error: int
    body: bytes


DIAGNOSTIC_COMMANDS = frozenset((0x01, 0x02, 0x03, 0x04, 0x05, 0x06))


def new_session_id(clock_ns: Optional[Callable[[], int]] = None) -> int:
    """生成非零会话号，不依赖随机源也能避免常见的固定值。"""

    source = clock_ns or time.time_ns
    value = int(source()) & 0xFFFFFFFF
    if value == 0:
        value = 1
    return value


class UartSessionClient:
    """实现握手、严格序号、重试和 STOP 诊断会话。"""

    def __init__(self, endpoint: ByteEndpoint, session_id: int,
                 *, response_timeout_ms: int = 50, retries: int = 3,
                 max_read_bytes: int = 512) -> None:
        if not 0 < session_id <= 0xFFFFFFFF:
            raise ValueError("session_id 必须是非零 u32")
        if response_timeout_ms <= 0 or retries <= 0 or max_read_bytes <= 0:
            raise ValueError("超时、重试次数和读取上限必须为正")
        self.endpoint = endpoint
        self.session_id = session_id
        self.response_timeout_ms = response_timeout_ms
        self.retries = retries
        self.max_read_bytes = max_read_bytes
        self.transport = NonBlockingTransport(endpoint)
        self.next_sequence = 0
        self.connected = False
        self.authority = False
        self.state = ClientState.DISCONNECTED
        self.lease_ms: Optional[int] = None
        self.lease_deadline_ms: Optional[int] = None
        self.events: list[SessionEvent] = []

    def hello(self, payload: bytes = b"", *, session_id: Optional[int] = None) -> SessionResponse:
        """发送 HELLO 并进入待机会话，payload 只能为空或 12 字节。"""

        if payload and len(payload) != 12:
            raise ValueError("HELLO 载荷必须为空或 12 字节")
        if session_id is not None:
            if not 0 < session_id <= 0xFFFFFFFF:
                raise ValueError("session_id 必须是非零 u32")
            self.session_id = session_id
        if self.connected:
            self._revoke("reconnect")
        else:
            self.transport.clear()
        try:
            response = self._request(0x01, payload, sequence=0)
        except UartSessionError:
            if self.transport.pending_frames:
                self._revoke("hello_failed")
            raise
        self.connected = (response.status, response.error) == (0, 0)
        self.authority = False
        if self.connected:
            self._set_state(ClientState.STANDBY, "hello")
            self.next_sequence = 1
            self.lease_ms = None
            self.lease_deadline_ms = None
        else:
            self._revoke("hello_rejected")
        return response

    def request(self, command: int, payload: bytes = b"") -> SessionResponse:
        """发送一个已放行的诊断命令，拒绝运动和参数命令。"""

        if command not in DIAGNOSTIC_COMMANDS:
            raise ValueError("当前会话客户端只允许诊断命令")
        if command != 0x01 and not self.connected:
            raise UartSessionError("尚未完成 HELLO")
        try:
            response = self._request(command, payload, sequence=self.next_sequence)
        except UartSessionError:
            if self.state is not ClientState.DISCONNECTED:
                self._revoke("transport_error")
            raise
        if response.status in (0, 1, 2, 3):
            self.next_sequence = (self.next_sequence + 1) & 0xFFFFFFFF
        if response.status != 0:
            self.authority = False
            self.lease_ms = None
            self.lease_deadline_ms = None
            if self.state is ClientState.AUTHORIZED:
                self._set_state(ClientState.STANDBY, "command_rejected")
        if command == 0x03 and response.status == 0:
            self.authority = False
            self.lease_ms = None
            self.lease_deadline_ms = None
            stop_state = int.from_bytes(response.body[:2], "little") if len(response.body) >= 2 else 2
            self._set_state(ClientState.FAULT if stop_state == 1 else ClientState.STANDBY, "stop")
        if command == 0x02 and response.status == 0 and response.body:
            status_state = response.body[0]
            if status_state == 1:
                self._enter_fault("fault_status")
            elif status_state == 2 and self.state is not ClientState.AUTHORIZED:
                self._set_state(ClientState.STANDBY, "status_standby")
        if command == 0x04 and response.status == 0 and len(response.body) >= 2:
            if int.from_bytes(response.body[:2], "little") != 0:
                self._enter_fault("fault_read")
        return response

    def stop(self) -> SessionResponse:
        """发送可重复执行的高优先级 STOP，并撤销本地授权标记。"""

        response = self.request(0x03)
        self.authority = False
        return response

    def grant_authority(self, lease_ms: int, *, now_ms: int) -> None:
        """记录上层已获得的有限授权，不发送运动命令。"""

        if not self.connected or self.state is not ClientState.STANDBY:
            raise UartSessionError("当前会话不在待机状态")
        if lease_ms <= 0:
            raise ValueError("lease_ms 必须为正")
        self.authority = True
        self.lease_ms = lease_ms
        self.lease_deadline_ms = now_ms + lease_ms
        self._set_state(ClientState.AUTHORIZED, "authorized", now_ms)

    def heartbeat(self, *, now_ms: int) -> SessionResponse:
        """发送 HEARTBEAT 并在成功后续租当前授权。"""

        self.tick(now_ms)
        if self.state is not ClientState.AUTHORIZED or self.lease_ms is None:
            raise UartSessionError("当前会话没有有效授权")
        response = self.request(0x06)
        if response.status == 0:
            self.lease_deadline_ms = now_ms + self.lease_ms
            self._set_state(ClientState.AUTHORIZED, "heartbeat", now_ms)
        return response

    def tick(self, now_ms: int) -> None:
        """检查主机侧授权租期，到期立即撤权。"""

        if (self.state is ClientState.AUTHORIZED and self.lease_deadline_ms is not None and
                now_ms >= self.lease_deadline_ms):
            self.authority = False
            self.lease_deadline_ms = None
            self._set_state(ClientState.STANDBY, "lease_expired", now_ms)

    def disconnect(self, reason: str = "disconnect", *, now_ms: int = 0) -> None:
        """处理串口拔出、进程退出或 MCU 复位并撤销授权。"""

        self._revoke(reason, now_ms)

    def process_exit(self, *, now_ms: int = 0) -> None:
        """进程退出前撤销本地会话授权。"""

        self.disconnect("process_exit", now_ms=now_ms)

    def mcu_reset(self, *, now_ms: int = 0) -> None:
        """记录 MCU 复位，旧会话失效。"""

        self.disconnect("mcu_reset", now_ms=now_ms)

    def _request(self, command: int, payload: bytes, sequence: int) -> SessionResponse:
        frame = Frame(command, self.session_id, sequence, payload)
        for _ in range(self.retries):
            self._send_frame(frame)
            response = self._wait_response(frame)
            if response is not None:
                return response
        self._revoke("timeout")
        raise UartTimeout(f"命令 0x{command:02x} 等待响应超时")

    def _send_frame(self, frame: Frame) -> None:
        if self.transport.enqueue(frame, priority=frame.frame_type == 0x03) != 0:
            raise UartSessionError("UART 发送队列已满")
        deadline = time.monotonic() + self.response_timeout_ms / 1000.0
        while self.transport.pending_frames:
            result = self.transport.flush()
            if result is FlushResult.ERROR:
                raise UartSessionError("UART 写入失败")
            if result is FlushResult.WOULD_BLOCK:
                if time.monotonic() >= deadline:
                    raise UartTimeout("UART 写入持续阻塞")
                time.sleep(0.001)

    def _wait_response(self, request: Frame) -> Optional[SessionResponse]:
        deadline = time.monotonic() + self.response_timeout_ms / 1000.0
        while time.monotonic() < deadline:
            remaining_ms = max(1, int((deadline - time.monotonic()) * 1000))
            read_errors = self.transport.stats.read_errors
            frames = self.transport.poll(remaining_ms, now_ms=int(time.monotonic() * 1000),
                                         max_bytes=self.max_read_bytes)
            if self.transport.stats.read_errors != read_errors:
                self._revoke("read_error")
                raise UartSessionError("UART 读取失败")
            for frame in frames:
                if frame.session != request.session or frame.sequence != request.sequence:
                    self.transport.stats.stale_frames += 1
                    continue
                if frame.frame_type != (request.frame_type | 0x80):
                    self._revoke("protocol_error")
                    raise UartProtocolError("响应类型与请求不匹配")
                if len(frame.payload) < 2:
                    self._revoke("protocol_error")
                    raise UartProtocolError("响应缺少 status/error")
                return SessionResponse(frame, frame.payload[0], frame.payload[1], frame.payload[2:])
        return None

    def _set_state(self, state: ClientState, code: str, now_ms: Optional[int] = None) -> None:
        previous = self.state
        self.state = state
        event_time = int(time.monotonic() * 1000) if now_ms is None else now_ms
        self.events.append(SessionEvent(code, event_time, previous, state))
        if len(self.events) > 32:
            del self.events[:-32]

    def _revoke(self, reason: str, now_ms: int = 0) -> None:
        self.connected = False
        self.authority = False
        self.lease_ms = None
        self.lease_deadline_ms = None
        self.next_sequence = 0
        self.transport.clear()
        self._set_state(ClientState.DISCONNECTED, reason, now_ms)

    def _enter_fault(self, reason: str) -> None:
        self.authority = False
        self.lease_ms = None
        self.lease_deadline_ms = None
        self._set_state(ClientState.FAULT, reason)
