import unittest

from shared.protocol import (
    MAX_MESSAGE_SIZE,
    MessageBuffer,
    MsgType,
    ProtocolError,
    encode,
    receive_one,
)
from shared.types import GameType, Side


class _FakeSocket:
    def __init__(self, chunks: list[bytes]):
        self._chunks = list(chunks)
        self.timeout = None

    def gettimeout(self):
        return self.timeout

    def settimeout(self, value):
        self.timeout = value

    def recv(self, _bufsize: int) -> bytes:
        if not self._chunks:
            return b""
        return self._chunks.pop(0)


class TestSharedTypes(unittest.TestCase):
    def test_side_opponent_and_str_enum_equality(self):
        self.assertEqual(Side.WHITE.opponent(), Side.BLACK)
        self.assertEqual(Side.BLACK.opponent(), Side.WHITE)
        self.assertEqual(Side.WHITE, "white")
        self.assertEqual(GameType.CHESS, "chess")
        self.assertEqual(MsgType.CHANGE_SIDE, "change_side")


class TestProtocolFraming(unittest.TestCase):
    def test_encode_and_single_frame_feed(self):
        raw = encode(MsgType.CONNECT, "Alice")
        self.assertTrue(raw.endswith(b"\n"))
        buf = MessageBuffer()
        msgs = buf.feed(raw)
        self.assertEqual(msgs, [{"type": "connect", "data": "Alice"}])

    def test_split_chunks_and_coalesced_frames(self):
        frame1 = encode(MsgType.PING, 1)
        frame2 = encode(MsgType.GLOBAL_CHAT, ["hi"])
        combined = b"\n" + frame1 + frame2 + b"  \n"
        mid = len(frame1) // 2

        buf = MessageBuffer()
        self.assertEqual(buf.feed(combined[:mid]), [])
        msgs = buf.feed(combined[mid:])
        self.assertEqual(
            msgs,
            [
                {"type": "ping", "data": 1},
                {"type": "global_chat", "data": ["hi"]},
            ],
        )

    def test_protocol_errors(self):
        buf = MessageBuffer()
        with self.assertRaises(ProtocolError):
            buf.feed(b"{not-json}\n")

        buf = MessageBuffer()
        with self.assertRaises(ProtocolError):
            buf.feed(b"[1, 2, 3]\n")

        buf = MessageBuffer()
        with self.assertRaises(ProtocolError):
            buf.feed(b'{"data": 1}\n')

        buf = MessageBuffer()
        with self.assertRaises(ProtocolError):
            buf.feed(b"x" * (MAX_MESSAGE_SIZE + 1))

    def test_receive_one_preserves_coalesced_remainder_and_handles_eof(self):
        coalesced = encode(MsgType.CONNECT, "Alice") + encode(MsgType.PING, "ok")
        sock = _FakeSocket([coalesced])
        buf = MessageBuffer()

        first = receive_one(sock, buf, timeout=2.5)
        second = receive_one(sock, buf, timeout=2.5)
        self.assertEqual(first, {"type": "connect", "data": "Alice"})
        self.assertEqual(second, {"type": "ping", "data": "ok"})
        self.assertIsNone(sock.gettimeout())

        with self.assertRaises(ConnectionError):
            receive_one(sock, buf, timeout=1.0)


if __name__ == "__main__":
    unittest.main()
