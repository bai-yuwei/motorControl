"""协议确认前伪终端回环测试。"""

from __future__ import annotations

import importlib.util
import struct
from pathlib import Path


ROOT = Path(__file__).parents[3]
MODULE_PATH = ROOT / "software" / "imx6ull" / "tools" / "pseudo_terminal.py"
SPEC = importlib.util.spec_from_file_location("pseudo_terminal", MODULE_PATH)
assert SPEC is not None and SPEC.loader is not None
PSEUDO = importlib.util.module_from_spec(SPEC)
import sys

sys.modules[SPEC.name] = PSEUDO
SPEC.loader.exec_module(PSEUDO)


def decode_one(data: bytes) -> PSEUDO.Frame:
    decoder = PSEUDO.FrameDecoder()
    frames = decoder.feed(data, 0)
    assert len(frames) == 1
    return frames[0]


def test_fixed_hello_vector_and_split_sticky_frames() -> None:
    hello = PSEUDO.Frame(0x01, 0x12345678, 0)
    assert hello.encode().hex(" ") == "a5 5a 01 01 00 00 78 56 34 12 00 00 00 00 55 d3"
    decoder = PSEUDO.FrameDecoder()
    combined = hello.encode() + PSEUDO.Frame(0x02, 0x12345678, 1).encode()
    frames = decoder.feed(combined[:7], 0) + decoder.feed(combined[7:], 1)
    assert [frame.frame_type for frame in frames] == [0x01, 0x02]


def test_crc_and_timeout_are_rejected() -> None:
    decoder = PSEUDO.FrameDecoder()
    corrupted = bytearray(PSEUDO.Frame(0x02, 1, 1).encode())
    corrupted[-1] ^= 0x01
    assert decoder.feed(bytes(corrupted), 0) == []
    assert decoder.crc_errors == 1
    decoder.feed(b"\xA5", 0)
    decoder.feed(b"\x5A", 101)
    assert decoder.timeouts == 1


def test_loopback_handshake_status_replay_gap_unknown_and_stop() -> None:
    mcu = PSEUDO.LoopbackMcu(boot_id=7, firmware_id=9)
    hello = PSEUDO.Frame(0x01, 0x12345678, 0)
    response = decode_one(PSEUDO.loopback_exchange(mcu, hello.encode(), [hello.encode()[:3], hello.encode()[3:]]))
    assert response.frame_type == 0x81
    assert response.payload[:2] == b"\x00\x00"
    status = PSEUDO.Frame(0x02, hello.session, 1)
    status_response = decode_one(PSEUDO.loopback_exchange(mcu, status.encode(), [status.encode()]))
    assert status_response.payload[0] == 0
    replay = decode_one(PSEUDO.loopback_exchange(mcu, status.encode(), [status.encode()]))
    assert replay == status_response
    gap = decode_one(PSEUDO.loopback_exchange(mcu, PSEUDO.Frame(0x02, hello.session, 3).encode(),
                                              [PSEUDO.Frame(0x02, hello.session, 3).encode()]))
    assert gap.payload[1] == 3
    unknown = PSEUDO.Frame(0x7F, hello.session, 2)
    unknown_response = decode_one(PSEUDO.loopback_exchange(mcu, unknown.encode(), [unknown.encode()]))
    assert unknown_response.payload[1] == 4
    stop = PSEUDO.Frame(0x03, hello.session, 99)
    stop_response = decode_one(PSEUDO.loopback_exchange(mcu, stop.encode(), [stop.encode()]))
    assert struct.unpack_from("<H", stop_response.payload, 2)[0] == 2


def test_new_mcu_rejects_old_session() -> None:
    mcu = PSEUDO.LoopbackMcu(boot_id=2)
    request = PSEUDO.Frame(0x02, 0x1234, 1)
    response = mcu.handle(request)
    assert response.payload[1] == 2


def test_version_body_has_fixed_offsets_and_matches_hello() -> None:
    mcu = PSEUDO.LoopbackMcu(firmware_id=0x12345678)
    mcu.handle(PSEUDO.Frame(1, 7, 0))
    response = decode_one(mcu.handle(PSEUDO.Frame(5, 7, 1)).encode())
    assert response.payload[:2] == b"\0\0"
    product, major, minor, patch, config, fw_id, digest = struct.unpack(
        "<8sBBBBI16s", response.payload[2:]
    )
    assert product == b"dc-servo"
    assert fw_id == 0x12345678
    assert digest == bytes(16)
