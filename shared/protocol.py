"""
Every message is a single JSON object {"type": "<MsgType>", "data": ...}
terminated by a newline ('\\n')
"""

from enum import StrEnum
import json
import socket

FORMAT = "utf-8"
DELIMITER = b"\n"
BUFF_SIZE = 4096
MAX_MESSAGE_SIZE = 4 * 1024 * 1024


class MsgType(StrEnum):
    CONNECT = "connect"
    DISCONNECT = "disconnect"
    PING = "ping"

    REQUEST_LOBBIES = "request_lobbies"
    CREATE_LOBBY = "create_lobby"
    JOIN_LOBBY = "join_lobby"
    LEAVE_LOBBY = "leave_lobby"
    UPDATE_LOBBY = "update_lobby"
    ADD_BOT = "add_bot"
    KICK_PLAYER = "kick_player"
    CHANGE_SIDE = "change_side"
    START_LOBBY = "start_lobby"

    MAKE_MOVE = "make_move"
    GAME_UPDATE = "game_update"
    MOVE_REJECTED = "move_rejected"
    GAME_OVER = "game_over"
    GAME_STATE = "game_state"
    RESIGN = "resign"

    MESSAGE = "message"
    GLOBAL_CHAT = "global_chat"
    LOBBY_CHAT = "lobby_chat"


class ProtocolError(Exception):
    pass


def get_local_ip() -> str:
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        s.connect(("10.255.255.255", 1))
        return s.getsockname()[0]
    except Exception:
        return "127.0.0.1"
    finally:
        s.close()


def encode(msg_type: MsgType | str, data=None) -> bytes:
    payload = {"type": str(msg_type), "data": data}
    return json.dumps(payload, separators=(",", ":")).encode(FORMAT) + DELIMITER


def send(sock: socket.socket, msg_type: MsgType | str, data=None) -> None:
    sock.sendall(encode(msg_type, data))


class MessageBuffer:
    def __init__(self):
        self._buffer = b""

    def feed(self, chunk: bytes) -> list[dict]:
        self._buffer += chunk
        messages = []
        while True:
            idx = self._buffer.find(DELIMITER)
            if idx == -1:
                break
            raw = self._buffer[:idx]
            self._buffer = self._buffer[idx + 1:]
            if not raw.strip():
                continue
            try:
                msg = json.loads(raw.decode(FORMAT))
            except (UnicodeDecodeError, json.JSONDecodeError) as error:
                raise ProtocolError(f"Invalid JSON message: {error}") from error
            if not isinstance(msg, dict) or "type" not in msg:
                raise ProtocolError("Message must be a JSON object with a 'type' field")
            messages.append(msg)
        if len(self._buffer) > MAX_MESSAGE_SIZE:
            raise ProtocolError("Message too big")
        return messages

def receive_one(sock: socket.socket, buf: MessageBuffer, timeout: float = 5.0) -> dict:
    previous_timeout = sock.gettimeout()
    sock.settimeout(timeout)
    try:
        pending = buf.feed(b"")
        while not pending:
            chunk = sock.recv(BUFF_SIZE)
            if not chunk:
                raise ConnectionError("Connection closed")
            pending = buf.feed(chunk)
        first = pending.pop(0)
        if pending:
            buf._buffer = b"".join(encode(m["type"], m.get("data")) for m in pending) + buf._buffer
        return first
    finally:
        sock.settimeout(previous_timeout)
