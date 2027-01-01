"""UART 会话客户端的离线回环测试。"""

from __future__ import annotations

from collections import deque
from contextlib import nullcontext
import json
from pathlib import Path
import socket
import sys
import time

import pytest

TOOLS = Path(__file__).parents[1] / "tools"
sys.path.insert(0, str(TOOLS))

from pseudo_terminal import Frame, FrameDecoder, LoopbackMcu
import uart_diagnostic
from uart_session import (
    ClientState,
    FlushResult,
    NonBlockingTransport,
    PosixSerialEndpoint,
    UartSessionClient,
    UartSessionError,
    UartTimeout,
    new_session_id,
)


def test_posix_endpoint_from_fd_reads_and_writes_socketpair() -> None:
    left, right = socket.socketpair()
    endpoint = PosixSerialEndpoint.from_socket(left)
    try:
        right.sendall(b"reply")
        assert endpoint.read(16, 100) == b"reply"
        assert endpoint.write(b"request") == len(b"request")
        assert right.recv(16) == b"request"
    finally:
        endpoint.close()
        right.close()


def test_posix_endpoint_rejects_invalid_read_limits() -> None:
    left, right = socket.socketpair()
    endpoint = PosixSerialEndpoint.from_socket(left)
    try:
        with pytest.raises(ValueError):
            endpoint.read(0, 10)
        with pytest.raises(ValueError):
            endpoint.read(1, -1)
    finally:
        endpoint.close()
        right.close()


def test_socket_eof_is_distinct_from_timeout() -> None:
    """对端关闭和暂时无数据必须可区分。"""
    left, right = socket.socketpair()
    with PosixSerialEndpoint.from_socket(left) as endpoint, right:
        assert endpoint.read(16, 0) == b""
        right.shutdown(socket.SHUT_WR)
        with pytest.raises(OSError):
            endpoint.read(16, 100)


@pytest.mark.parametrize("reset", ["disconnect", "mcu_reset", "hello"])
def test_reconnect_discards_partial_response_and_pending_requests(reset: str) -> None:
    """前一会话残留的大帧不能吞掉新握手，旧队列也不能跨会话发出。"""
    endpoint = LoopbackEndpoint(LoopbackMcu(), max_write=64)
    client = UartSessionClient(endpoint, 12, response_timeout_ms=20, retries=1)
    client.hello()
    client.grant_authority(100, now_ms=0)
    endpoint.rx.extend(Frame(0x82, 12, 1, bytes(256)).encode()[:14])
    client.transport.poll(0, now_ms=int(time.monotonic() * 1000))
    client.transport.enqueue(Frame(2, 12, 1))
    if reset != "hello":
        getattr(client, reset)()
    assert client.hello(session_id=13).status == 0
    assert client.state is ClientState.STANDBY
    assert not client.authority and client.lease_deadline_ms is None
    assert client.transport.stats.tx_sent_frames == 2
    assert client.request(2).status == 0


class LoopbackEndpoint:
    """用伪 MCU 模拟部分写入、丢响应和分段读取。"""

    def __init__(self, mcu: LoopbackMcu, *, max_write: int = 5,
                 drop_responses: int = 0) -> None:
        self.mcu = mcu
        self.max_write = max_write
        self.drop_responses = drop_responses
        self.decoder = FrameDecoder()
        self.rx = deque()

    def write(self, data: bytes) -> int:
        amount = min(len(data), self.max_write)
        for frame in self.decoder.feed(data[:amount], 0):
            if self.drop_responses:
                self.drop_responses -= 1
                continue
            self.rx.extend(self.mcu.handle(frame).encode())
        return amount

    def read(self, max_bytes: int, timeout_ms: int) -> bytes:
        del timeout_ms
        if not self.rx:
            return b""
        return bytes(self.rx.popleft() for _ in range(min(max_bytes, len(self.rx))))


class BufferedEndpoint:
    """记录写入并按脚本返回接收字节。"""

    def __init__(self, *, max_write: int = 3, reads: list[bytes] | None = None) -> None:
        self.max_write = max_write
        self.written = bytearray()
        self.reads = deque(reads or [])

    def write(self, data: bytes) -> int:
        amount = min(len(data), self.max_write)
        self.written.extend(data[:amount])
        return amount

    def read(self, max_bytes: int, timeout_ms: int) -> bytes:
        del timeout_ms
        if not self.reads:
            return b""
        return self.reads.popleft()[:max_bytes]


class ReadErrorEndpoint(BufferedEndpoint):
    """模拟串口读取失败。"""

    def read(self, max_bytes: int, timeout_ms: int) -> bytes:
        del max_bytes, timeout_ms
        raise OSError("read failed")


class FaultMcu(LoopbackMcu):
    """返回故障锁存状态的伪 MCU。"""

    def handle(self, request: Frame) -> Frame:
        response = super().handle(request)
        if request.frame_type == 0x02 and response.payload[0] == 0:
            body = bytearray(response.payload[2:])
            body[0] = 1
            response = Frame(response.frame_type, response.session, response.sequence,
                             response.payload[:2] + bytes(body))
        return response


def test_session_handshake_status_and_stop_with_partial_io() -> None:
    endpoint = LoopbackEndpoint(LoopbackMcu(boot_id=7, firmware_id=9), max_write=3)
    client = UartSessionClient(endpoint, 0x12345678, response_timeout_ms=5)
    hello = client.hello()
    assert (hello.status, hello.error) == (0, 0)
    assert client.connected is True
    status = client.request(0x02)
    assert status.status == 0
    assert status.body[0] == 2
    stopped = client.stop()
    assert stopped.status == 0
    assert client.authority is False


@pytest.mark.parametrize("hello, commands", [
    (b"\1\2", [1]),
    (b"\0\1\1", [1]),
    (b"\0\0\1", [1, 5]),
])
def test_pc_cli_preserves_rejection(monkeypatch, capsys, hello, commands) -> None:
    """PC CLI 保留拒绝帧，只有握手成功才允许继续查询。"""
    endpoint = BufferedEndpoint(max_write=64, reads=[
        Frame(0x81, 7, 0, hello).encode(),
        Frame(0x85, 7, 1, b"\1\4").encode(),
    ])
    monkeypatch.setattr(uart_diagnostic, "PosixSerialEndpoint",
                        lambda *args, **kwargs: nullcontext(endpoint))
    monkeypatch.setattr(sys, "argv", ["diag", "--device", "fake", "--session-id", "7", "version"])
    assert uart_diagnostic.main() == 1
    frames = FrameDecoder().feed(bytes(endpoint.written), 0)
    assert [frame.frame_type for frame in frames] == commands
    report = json.loads(capsys.readouterr().out)
    assert report["hello"]["error"] == hello[1]
    assert ("version" in report) == (5 in commands)


def test_timeout_retries_same_frame_and_preserves_sequence() -> None:
    endpoint = LoopbackEndpoint(LoopbackMcu(), max_write=64, drop_responses=1)
    client = UartSessionClient(endpoint, 1, response_timeout_ms=2, retries=2)
    response = client.hello()
    assert response.status == 0
    assert client.next_sequence == 1


def test_rejects_motion_command_and_invalid_session_id() -> None:
    with pytest.raises(ValueError):
        UartSessionClient(LoopbackEndpoint(LoopbackMcu()), 0)
    client = UartSessionClient(LoopbackEndpoint(LoopbackMcu()), 1)
    with pytest.raises(ValueError):
        client.request(0x12)


def test_timeout_is_reported_when_endpoint_drops_all_responses() -> None:
    endpoint = LoopbackEndpoint(LoopbackMcu(), drop_responses=20)
    client = UartSessionClient(endpoint, new_session_id(lambda: 2),
                               response_timeout_ms=1, retries=2)
    with pytest.raises(UartTimeout):
        client.hello()


def test_nonblocking_transport_prioritizes_stop_and_counts_partial_writes() -> None:
    endpoint = BufferedEndpoint(max_write=3)
    transport = NonBlockingTransport(endpoint, max_queued_frames=4)
    normal = Frame(0x02, 1, 1)
    stop = Frame(0x03, 1, 2)
    assert transport.enqueue(normal) == 0
    assert transport.enqueue(stop, priority=True) == 0
    results = []
    while transport.pending_frames:
        results.append(transport.flush())
    decoder = FrameDecoder()
    decoded = decoder.feed(bytes(endpoint.written), 0)
    assert [frame.frame_type for frame in decoded] == [0x03, 0x02]
    assert FlushResult.DONE in results
    assert transport.stats.partial_writes > 0
    assert transport.stats.tx_sent_frames == 2


def test_nonblocking_transport_tracks_crc_and_frame_timeout() -> None:
    valid = Frame(0x02, 1, 1).encode()
    corrupted = bytearray(valid)
    corrupted[-1] ^= 0x01
    half = valid[:5]
    endpoint = BufferedEndpoint(reads=[bytes(corrupted), half, b""])
    transport = NonBlockingTransport(endpoint)
    assert transport.poll(0, now_ms=0) == []
    assert transport.stats.crc_errors == 1
    assert transport.poll(0, now_ms=1) == []
    assert transport.poll(0, now_ms=102) == []
    assert transport.stats.timeouts == 1


def test_session_lease_disconnect_and_reconnect_return_to_standby() -> None:
    endpoint = LoopbackEndpoint(LoopbackMcu(), max_write=64)
    client = UartSessionClient(endpoint, 1, response_timeout_ms=5)
    assert client.hello().status == 0
    client.grant_authority(lease_ms=10, now_ms=100)
    assert client.state is ClientState.AUTHORIZED
    client.tick(109)
    assert client.state is ClientState.AUTHORIZED
    client.tick(110)
    assert client.state is ClientState.STANDBY
    assert client.authority is False
    client.disconnect("serial_unplug", now_ms=111)
    assert client.state is ClientState.DISCONNECTED
    assert client.hello(session_id=2).status == 0
    assert client.state is ClientState.STANDBY
    assert client.authority is False
    assert [event.code for event in client.events[-3:]] == [
        "lease_expired", "serial_unplug", "hello"
    ]


def test_request_timeout_revokes_authority_and_records_event() -> None:
    endpoint = LoopbackEndpoint(LoopbackMcu(), max_write=64)
    client = UartSessionClient(endpoint, 1, response_timeout_ms=1, retries=1)
    assert client.hello().status == 0
    client.grant_authority(lease_ms=100, now_ms=0)
    endpoint.drop_responses = 10
    with pytest.raises(UartTimeout):
        client.request(0x02)
    assert client.state is ClientState.DISCONNECTED
    assert client.authority is False
    assert client.events[-1].code == "timeout"


def test_nonblocking_transport_counts_bytes_discarded_before_sync() -> None:
    endpoint = BufferedEndpoint(reads=[b"\x00\x01\xA5"])
    transport = NonBlockingTransport(endpoint)
    assert transport.poll(0, now_ms=0) == []
    assert transport.stats.bad_sync == 2


def test_session_read_error_revokes_without_waiting_for_retry_timeout() -> None:
    client = UartSessionClient(ReadErrorEndpoint(), 1, response_timeout_ms=5, retries=2)
    with pytest.raises(UartSessionError, match="读取"):
        client.hello()
    assert client.state is ClientState.DISCONNECTED
    assert client.events[-1].code == "read_error"


def test_mcu_reset_invalidates_sequence_and_process_exit_revokes_session() -> None:
    endpoint = LoopbackEndpoint(LoopbackMcu(), max_write=64)
    client = UartSessionClient(endpoint, 1, response_timeout_ms=5)
    assert client.hello().status == 0
    assert client.next_sequence == 1
    client.mcu_reset(now_ms=20)
    assert client.state is ClientState.DISCONNECTED
    assert client.next_sequence == 0
    client.process_exit(now_ms=21)
    assert client.state is ClientState.DISCONNECTED
    assert client.authority is False
    assert client.events[-1].code == "process_exit"


def test_heartbeat_renews_authority_lease_without_changing_control_sequence() -> None:
    endpoint = LoopbackEndpoint(LoopbackMcu(), max_write=64)
    client = UartSessionClient(endpoint, 1, response_timeout_ms=5)
    assert client.hello().status == 0
    client.grant_authority(lease_ms=10, now_ms=100)
    sequence_before = client.next_sequence
    response = client.heartbeat(now_ms=109)
    assert response.status == 0
    assert client.state is ClientState.AUTHORIZED
    assert client.next_sequence == sequence_before + 1
    client.tick(118)
    assert client.state is ClientState.AUTHORIZED
    client.tick(119)
    assert client.state is ClientState.STANDBY
    assert client.events[-2].code == "heartbeat"


def test_fault_status_revokes_authority_and_enters_fault_state() -> None:
    endpoint = LoopbackEndpoint(FaultMcu(), max_write=64)
    client = UartSessionClient(endpoint, 1, response_timeout_ms=5)
    assert client.hello().status == 0
    client.grant_authority(lease_ms=100, now_ms=0)
    assert client.request(0x02).status == 0
    assert client.state is ClientState.FAULT
    assert client.authority is False
    with pytest.raises(UartSessionError):
        client.grant_authority(lease_ms=100, now_ms=1)
