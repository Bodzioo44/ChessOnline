import select
import socket
from time import localtime, strftime

from server.bot_worker import BotWorker
from server.lobby import Lobby
from server.player import Player
from shared.protocol import (
    BUFF_SIZE,
    MessageBuffer,
    MsgType,
    ProtocolError,
    receive_one,
    send as proto_send,
)
from shared.types import GameType


class Server:
    def __init__(self, ip: str, port: int = 4444):
        self.ip = ip
        self.port = port
        self.addr = (self.ip, self.port)
        self.running = True

        self.lobbies: dict[int, Lobby] = {}
        self.players: dict[socket.socket, Player] = {}
        self.disconnected_players: dict[str, Player] = {}
        self.pinged_conns: list[socket.socket] = []
        self.recv_buffers: dict[socket.socket, MessageBuffer] = {}
        self.bot_worker = BotWorker()

        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)

    def start(self):
        self.sock.bind(self.addr)
        self.port = self.sock.getsockname()[1]
        print(f"Starting server at {self.ip}:{self.port}")
        self.listen_for_connections()

    def disconnect(self, sock: socket.socket):
        player = self.players.pop(sock, None)
        self.recv_buffers.pop(sock, None)
        if sock in self.pinged_conns:
            self.pinged_conns.remove(sock)
        try:
            sock.close()
        except OSError:
            pass
        if player is None:
            return
        print(f"{player.name} disconnected.")

        if lobby := player.lobby:
            before = self._lobby_list()
            messages, add_disconnected, remove_lobby = lobby.disconnect_player(player)
            if remove_lobby:
                self.bot_worker.cancel(lobby.id)
                for p in lobby.disconnected_players:
                    self.disconnected_players.pop(p.name, None)
                self.lobbies.pop(lobby.id, None)
            elif add_disconnected:
                self.disconnected_players[player.name] = player
            self._send_messages(messages)
            if self._lobby_list() != before:
                self._broadcast_lobbies()

    def reconnect(self, name: str, sock: socket.socket, recv_buffer: MessageBuffer):
        player = self.disconnected_players.pop(name)
        player.reconnect(sock)
        self.players[sock] = player
        self.recv_buffers[sock] = recv_buffer
        print(f"Reconnected {player.name}")

        lobby = player.lobby
        before = self._lobby_list()
        self._send_messages(lobby.reconnect_player(player))
        self._schedule_bot_if_needed(lobby)
        if self._lobby_list() != before:
            self._broadcast_lobbies(exclude_sock=sock)

    def _send_messages(self, messages: list[tuple[Player, MsgType, object]]):
        for player, msg_type, data in messages:
            if player.sock is not None:
                self.send(player.sock, msg_type, data)

    def _schedule_bot_if_needed(self, lobby: Lobby | None):
        if lobby is None or not lobby.live or lobby.session is None:
            return
        bot = lobby.session.pending_bot()
        if bot is None:
            return
        self.bot_worker.submit(
            lobby_id=lobby.id,
            ply=lobby.session.ply,
            game_type_name=str(lobby.type),
            board_dict=lobby.session.board.to_dict(),
            config=bot.bot_config,
        )

    def _poll_bots(self):
        for lobby_id, ply, bot_result, error in self.bot_worker.poll():
            lobby = self.lobbies.get(lobby_id)
            if lobby is None or not lobby.live or lobby.session is None:
                continue
            if ply != lobby.session.ply:
                continue
            bot = lobby.session.pending_bot()
            if bot is None:
                continue
            if error is not None or not isinstance(bot_result, dict):
                print(f"Bot error in lobby {lobby.id}: {error}")
                continue
            messages = lobby.make_move(
                bot,
                {
                    "move": bot_result["move"],
                    "ply": ply,
                    "simulated_moves": bot_result.get("simulated_moves"),
                },
            )
            self._send_messages(messages)
            self._schedule_bot_if_needed(lobby)

    def handle_message(self, msg: dict, current_sock: socket.socket):
        player = self.players.get(current_sock)
        if player is None:
            return
        lobby = player.lobby
        msg_type = msg.get("type")
        data = msg.get("data")

        match msg_type:
            case MsgType.REQUEST_LOBBIES:
                self.send(current_sock, MsgType.REQUEST_LOBBIES, self._lobby_list())

            case MsgType.CREATE_LOBBY:
                if lobby is not None:
                    self.send(current_sock, MsgType.MESSAGE, ["Cannot create a lobby while in another lobby."])
                    return
                lobby_id = self._next_lobby_id()
                before = self._lobby_list()
                try:
                    if isinstance(data, dict):
                        game_name = data["game"]
                        options = data.get("options")
                    else:
                        game_name = data
                        options = None
                    game_type = GameType(game_name)
                    new_lobby = Lobby(game_type, lobby_id, options=options)
                    self.lobbies[lobby_id] = new_lobby
                    self._send_messages(new_lobby.join(player))
                    if self._lobby_list() != before:
                        self._broadcast_lobbies()
                except (KeyError, ValueError, TypeError) as error:
                    self.send(current_sock, MsgType.MESSAGE, [f"Invalid lobby type: {error}"])

            case MsgType.JOIN_LOBBY:
                try:
                    lobby_id = int(data)
                except (TypeError, ValueError):
                    self.send(current_sock, MsgType.MESSAGE, ["Invalid lobby id."])
                    return
                target_lobby = self.lobbies.get(lobby_id)
                if target_lobby is None:
                    self.send(current_sock, MsgType.MESSAGE, ["Invalid lobby id."])
                else:
                    before = self._lobby_list()
                    self._send_messages(target_lobby.join(player))
                    if self._lobby_list() != before:
                        self._broadcast_lobbies()

            case MsgType.ADD_BOT:
                if lobby is not None:
                    before = self._lobby_list()
                    self._send_messages(lobby.add_bot(player, data))
                    if self._lobby_list() != before:
                        self._broadcast_lobbies()
                else:
                    self.send(current_sock, MsgType.MESSAGE, ["Join a lobby first."])

            case MsgType.KICK_PLAYER:
                if lobby is not None:
                    before = self._lobby_list()
                    messages, kicked = lobby.kick(player, str(data))
                    self._send_messages(messages)
                    if kicked is not None and kicked.sock is not None:
                        self.send(kicked.sock, MsgType.LEAVE_LOBBY, self._lobby_list())
                        self.send(kicked.sock, MsgType.MESSAGE, ["You were kicked from the lobby."])
                    if self._lobby_list() != before:
                        self._broadcast_lobbies(exclude_sock=kicked.sock if kicked is not None else None)
                else:
                    self.send(current_sock, MsgType.MESSAGE, ["Join a lobby first."])

            case MsgType.CHANGE_SIDE:
                if lobby is not None:
                    side_name = data.get("side") if isinstance(data, dict) else data
                    self._send_messages(lobby.change_side(player, side_name))
                else:
                    self.send(current_sock, MsgType.MESSAGE, ["Join a lobby first."])

            case MsgType.LEAVE_LOBBY:
                if lobby is not None:
                    before = self._lobby_list()
                    messages, remove_lobby = lobby.leave(player)
                    if remove_lobby:
                        self.bot_worker.cancel(lobby.id)
                        for p in lobby.disconnected_players:
                            self.disconnected_players.pop(p.name, None)
                        self.lobbies.pop(lobby.id, None)
                    else:
                        self._send_messages(messages)
                    if player.lobby is None:
                        self.send(current_sock, MsgType.LEAVE_LOBBY, self._lobby_list())
                    if self._lobby_list() != before:
                        self._broadcast_lobbies(exclude_sock=current_sock if player.lobby is None else None)
                else:
                    self.send(current_sock, MsgType.MESSAGE, ["Player not in a lobby."])

            case MsgType.START_LOBBY:
                if lobby is not None:
                    before = self._lobby_list()
                    self._send_messages(lobby.start(player))
                    self._schedule_bot_if_needed(lobby)
                    if self._lobby_list() != before:
                        self._broadcast_lobbies()
                else:
                    self.send(current_sock, MsgType.MESSAGE, ["Not inside a lobby."])

            case MsgType.MAKE_MOVE:
                if lobby is not None and lobby.live:
                    self._send_messages(lobby.make_move(player, data))
                    self._schedule_bot_if_needed(lobby)
                else:
                    self.send(current_sock, MsgType.MESSAGE, ["Join or start a lobby first."])

            case MsgType.RESIGN:
                if lobby is not None and lobby.live:
                    self.bot_worker.cancel(lobby.id)
                    self._send_messages(lobby.resign(player))
                else:
                    self.send(current_sock, MsgType.MESSAGE, ["Not in a live game."])

            case MsgType.GAME_STATE:
                if lobby is not None and lobby.live and lobby.session is not None:
                    self.send(current_sock, MsgType.GAME_STATE, lobby.session.snapshot(player))
                else:
                    self.send(current_sock, MsgType.MESSAGE, ["Not in a live game."])

            case MsgType.LOBBY_CHAT:
                if lobby is not None:
                    self.send_lobby(lobby, MsgType.LOBBY_CHAT, data)
                else:
                    self.send(current_sock, MsgType.LOBBY_CHAT, ["Join a lobby first!"])

            case MsgType.GLOBAL_CHAT:
                self.send_all(MsgType.GLOBAL_CHAT, data)

            case MsgType.PING:
                if current_sock in self.pinged_conns:
                    self.pinged_conns.remove(current_sock)

            case MsgType.DISCONNECT:
                self.disconnect(current_sock)

            case _:
                print(f"Invalid message type: {msg_type}")

    def listen_for_connections(self):
        self.sock.listen()
        print(f"Listening at {self.ip}:{self.port}")
        try:
            while self.running:
                timeout = 0.05 if self.bot_worker.has_pending() else 0.5
                all_inputs = [self.sock] + list(self.players.keys())
                try:
                    readable, _, _ = select.select(all_inputs, [], [], timeout)
                except (OSError, ValueError):
                    if not self.running:
                        break
                    raise

                for sock in readable:
                    if sock == self.sock:
                        self._accept_connection()
                    else:
                        self._read_client(sock)

                self._poll_bots()
        except KeyboardInterrupt:
            print("Keyboard Interrupt")
        finally:
            self.running = False
            self.bot_worker.shutdown()
            try:
                self.sock.close()
            except OSError:
                pass

    def _accept_connection(self):
        try:
            conn, addr = self.sock.accept()
        except OSError:
            return
        buf = MessageBuffer()
        try:
            hello = receive_one(conn, buf, timeout=5.0)
            if hello.get("type") != MsgType.CONNECT or not hello.get("data"):
                raise ValueError("Expected connect handshake")
            player_tag = str(hello["data"])
        except Exception as error:
            print(f"Handshake failed from {addr}: {error}")
            try:
                conn.close()
            except OSError:
                pass
            return

        taken_sock = self._find_player_sock(player_tag)
        if taken_sock is not None:
            if taken_sock in self.pinged_conns:
                self.disconnect(taken_sock)
                if player_tag in self.disconnected_players:
                    self.reconnect(player_tag, conn, buf)
                else:
                    self._register_player(player_tag, conn, addr, buf)
            else:
                self.pinged_conns.append(taken_sock)
                self.send(taken_sock, MsgType.PING, "connection_check")
                self.send(
                    conn,
                    MsgType.DISCONNECT,
                    ["Name already taken. If it is yours, try connecting again."],
                )
                try:
                    conn.close()
                except OSError:
                    pass
        elif player_tag in self.disconnected_players:
            self.reconnect(player_tag, conn, buf)
        else:
            self._register_player(player_tag, conn, addr, buf)

    def _register_player(self, player_tag: str, conn: socket.socket, addr, buf: MessageBuffer):
        new_player = Player(player_tag, conn)
        self.players[conn] = new_player
        self.recv_buffers[conn] = buf
        now = strftime("%H:%M:%S", localtime())
        print(f"{addr[0]}:{addr[1]} connected as {new_player.name} at {now}")
        self.send(conn, MsgType.MESSAGE, [f"Connected as {new_player.name} at {now}"])
        self.send(conn, MsgType.REQUEST_LOBBIES, self._lobby_list())

    def _read_client(self, sock: socket.socket):
        buf = self.recv_buffers.get(sock)
        if buf is None:
            self.disconnect(sock)
            return
        try:
            chunk = sock.recv(BUFF_SIZE)
            if not chunk:
                self.disconnect(sock)
                return
            messages = buf.feed(chunk)
        except (socket.error, ProtocolError, ConnectionError) as error:
            print(f"Socket/protocol error: {error}")
            self.disconnect(sock)
            return

        for msg in messages:
            if sock not in self.players:
                break
            self.handle_message(msg, sock)

    def send(self, conn: socket.socket, msg_type: MsgType | str, data=None):
        if conn is None:
            return
        try:
            proto_send(conn, msg_type, data)
        except OSError as error:
            print(f"Send failed: {error}")

    def send_lobby(self, lobby: Lobby, msg_type: MsgType | str, data=None):
        for player in lobby.players:
            if player.sock is not None:
                self.send(player.sock, msg_type, data)

    def send_all(self, msg_type: MsgType | str, data=None):
        for sock in list(self.players.keys()):
            self.send(sock, msg_type, data)

    def _lobby_list(self) -> list:
        return [lobby.get_list_entry() for lobby in self.lobbies.values()]

    def _broadcast_lobbies(self, exclude_sock: socket.socket | None = None):
        lobbies = self._lobby_list()
        for sock, player in list(self.players.items()):
            if sock != exclude_sock and player.lobby is None:
                self.send(sock, MsgType.REQUEST_LOBBIES, lobbies)

    def _find_player_sock(self, tag: str) -> socket.socket | None:
        for sock, player in self.players.items():
            if player.name == tag:
                return sock
        return None

    def _next_lobby_id(self) -> int:
        i = 1
        while i in self.lobbies:
            i += 1
        return i
