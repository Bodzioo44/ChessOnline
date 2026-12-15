import select
import socket
from time import monotonic

from PyQt6.QtCore import QObject, QThread, pyqtSignal

from shared.protocol import BUFF_SIZE, MessageBuffer, MsgType, ProtocolError, send as proto_send


class ListeningThread(QThread):
    message_received = pyqtSignal(dict)
    connection_lost = pyqtSignal(str)

    def __init__(self, sock: socket.socket, parent=None):
        super().__init__(parent)
        self._sock = sock
        self._running = True
        self._buffer = MessageBuffer()

    def run(self):
        while self._running:
            try:
                readable, _, _ = select.select([self._sock], [], [], 0.2)
            except (OSError, ValueError):
                break
            if not readable:
                continue
            try:
                chunk = self._sock.recv(BUFF_SIZE)
                if not chunk:
                    if self._running:
                        self.connection_lost.emit("Server closed the connection.")
                    break
                for message in self._buffer.feed(chunk):
                    self.message_received.emit(message)
            except (socket.error, ProtocolError) as error:
                if self._running:
                    self.connection_lost.emit(str(error))
                break

    def stop(self):
        self._running = False
        self.wait()


class NetworkClient(QObject):
    """Socket client emitting Qt signals so UI stays decoupled from networking."""

    connected = pyqtSignal()
    disconnected = pyqtSignal(str)
    lobbies_received = pyqtSignal(list)
    lobby_joined = pyqtSignal(dict)
    lobby_updated = pyqtSignal(dict)
    lobby_left = pyqtSignal(list)
    game_state_received = pyqtSignal(dict)
    game_update_received = pyqtSignal(dict)
    move_rejected = pyqtSignal(dict)
    game_over = pyqtSignal(dict)
    message_received = pyqtSignal(list)
    global_chat_received = pyqtSignal(list)
    lobby_chat_received = pyqtSignal(list)
    server_activity = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.sock: socket.socket | None = None
        self._thread: ListeningThread | None = None
        self.name: str = ""
        self.ip: str = ""
        self.port: int = 0
        self.last_comm_time: float | None = None
        self.running: bool = False
        self.current_lobby_type: str | None = None

    def connect_to_server(self, name: str, ip: str, port: int = 4444):
        if self.running:
            self.disconnect_from_server()
        self.name = name
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(5)
        sock.connect((ip, port))
        proto_send(sock, MsgType.CONNECT, name)
        sock.settimeout(None)

        self.sock = sock
        self.ip = ip
        self.port = port
        self.last_comm_time = monotonic()
        self.running = True
        self._thread = ListeningThread(sock, self)
        self._thread.message_received.connect(self._handle_message)
        self._thread.connection_lost.connect(self._on_connection_lost)
        self._thread.start()
        self.connected.emit()

    def disconnect_from_server(self, reason: str = ""):
        was_running = self.running
        self.running = False
        if self._thread is not None:
            self._thread.stop()
            self._thread = None
        if self.sock is not None:
            try:
                self.sock.close()
            except OSError:
                pass
            self.sock = None
        self.ip = ""
        self.port = 0
        self.last_comm_time = None
        self.current_lobby_type = None
        if was_running:
            self.disconnected.emit(reason)

    def send(self, msg_type: MsgType | str, data=None):
        if self.sock is None or not self.running:
            return
        try:
            proto_send(self.sock, msg_type, data)
        except OSError as error:
            self._on_connection_lost(str(error))

    def _on_connection_lost(self, reason: str):
        self.disconnect_from_server(reason)

    def _handle_message(self, message: dict):
        self.last_comm_time = monotonic()
        self.server_activity.emit()
        msg_type = message.get("type")
        data = message.get("data")

        match msg_type:
            case MsgType.REQUEST_LOBBIES:
                self.lobbies_received.emit(data or [])

            case MsgType.JOIN_LOBBY:
                if isinstance(data, dict):
                    self.current_lobby_type = data.get("game_type")
                    self.lobby_joined.emit(data)

            case MsgType.UPDATE_LOBBY:
                if isinstance(data, dict):
                    self.lobby_updated.emit(data)
                else:
                    self.lobby_updated.emit({"players": data or [], "host": None})

            case MsgType.LEAVE_LOBBY:
                self.current_lobby_type = None
                self.lobby_left.emit(data if isinstance(data, list) else [])

            case MsgType.START_LOBBY:
                if isinstance(data, (list, tuple)) and data:
                    self.current_lobby_type = data[0]

            case MsgType.GAME_STATE:
                if isinstance(data, dict):
                    if data.get("game_type"):
                        self.current_lobby_type = data["game_type"]
                    self.game_state_received.emit(data)

            case MsgType.GAME_UPDATE:
                if isinstance(data, dict):
                    self.game_update_received.emit(data)

            case MsgType.MOVE_REJECTED:
                if isinstance(data, dict):
                    self.move_rejected.emit(data)

            case MsgType.GAME_OVER:
                if isinstance(data, dict):
                    self.game_over.emit(data)

            case MsgType.PING:
                self.send(MsgType.PING, data)

            case MsgType.MESSAGE:
                self.message_received.emit(list(data) if isinstance(data, list) else [str(data)])

            case MsgType.GLOBAL_CHAT:
                self.global_chat_received.emit(list(data) if isinstance(data, list) else [str(data)])

            case MsgType.LOBBY_CHAT:
                self.lobby_chat_received.emit(list(data) if isinstance(data, list) else [str(data)])

            case MsgType.DISCONNECT:
                reason = "\n".join(data) if isinstance(data, list) else str(data or "")
                self.disconnect_from_server(reason)
