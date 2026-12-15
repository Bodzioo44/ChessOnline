from bots.base import BotConfig
from bots.factory import create_bot
from games.registry import get_game_definition
from server.player import BotPlayer, Player
from server.session import GameSession
from shared.protocol import MsgType
from shared.types import GameType, Side


class Lobby:
    def __init__(self, game_type: GameType, lobby_id: int, options: dict | None = None):
        self.type = game_type
        self.game_def = get_game_definition(game_type)
        self.size = self.game_def.player_count
        self.options = {**self.game_def.default_options(), **(options or {})}
        self.live = False
        self.id = lobby_id
        self.sides_map: dict[Player, Side] = {}

        self.players: list[Player] = []
        self.host: Player | None = None
        self.session: GameSession | None = None
        self.disconnected_players: list[Player] = []
        self._bot_counter = 0

    @property
    def player_count(self) -> int:
        return len(self.players)

    @property
    def human_players(self) -> list[Player]:
        return [p for p in self.players if not p.is_bot]

    def get_list_entry(self) -> dict:
        return {
            "id": self.id,
            "players": [p.name for p in self.players],
            "size": self.size,
            "game_type": str(self.type),
            "game_name": self.game_def.display_name,
            "live": self.live,
        }

    def get_players_info(self) -> list:
        return [p.get_info() for p in self.players]

    def get_update_payload(self) -> dict:
        return {
            "players": self.get_players_info(),
            "host": self.host.name if self.host else None,
        }

    def get_lobby_info(self) -> dict:
        return {
            "id": self.id,
            "game_type": str(self.type),
            "size": self.size,
            "players": self.get_players_info(),
            "host": self.host.name if self.host else None,
            "sides": [str(s) for s in self.game_def.sides],
        }

    def _add_player(self, player: Player):
        if self.host is None and not player.is_bot:
            self.host = player
        self.players.append(player)
        self._assign_side(player)
        player.join_lobby(self)

    def _remove_player(self, player: Player):
        if player in self.players:
            self.players.remove(player)
        self.sides_map.pop(player, None)
        player.leave_lobby()

    def _clear_bots(self):
        for bot in [p for p in self.players if p.is_bot]:
            self._remove_player(bot)

    def _assign_side(self, player: Player):
        taken = set(self.sides_map.values())
        for side in self.game_def.sides:
            if side not in taken:
                self.sides_map[player] = side
                player.side = side
                break

    def join(self, player: Player) -> list[tuple[Player, MsgType, object]]:
        if self.live:
            return [(player, MsgType.MESSAGE, ["Lobby already started."])]
        if player.lobby == self:
            return [(player, MsgType.MESSAGE, ["Player already in this lobby."])]
        if player.lobby is not None:
            return [(player, MsgType.MESSAGE, ["Cannot join multiple lobbies."])]
        if self.player_count >= self.size:
            return [(player, MsgType.MESSAGE, ["Lobby is full."])]

        self._add_player(player)
        out: list[tuple[Player, MsgType, object]] = []
        payload = self.get_update_payload()
        for p in self.players:
            out.append((p, MsgType.MESSAGE, [f"{player.name} has joined the lobby."]))
            out.append((p, MsgType.UPDATE_LOBBY, payload))
        out.append((player, MsgType.JOIN_LOBBY, self.get_lobby_info()))
        return out

    def add_bot(self, requesting_player: Player, config_dict: dict | None = None) -> list[tuple[Player, MsgType, object]]:
        if requesting_player != self.host:
            return [(requesting_player, MsgType.MESSAGE, ["Only host can add a bot."])]
        if self.live:
            return [(requesting_player, MsgType.MESSAGE, ["Cannot add bots to a live lobby."])]
        if self.player_count >= self.size:
            return [(requesting_player, MsgType.MESSAGE, ["Lobby is full."])]

        try:
            config = BotConfig.from_dict(config_dict)
            create_bot(config)
        except (ValueError, TypeError) as error:
            return [(requesting_player, MsgType.MESSAGE, [f"Invalid bot configuration: {error}"])]

        self._bot_counter += 1
        bot_name = config.display_name(self._bot_counter)
        while any(p.name == bot_name for p in self.players):
            self._bot_counter += 1
            bot_name = config.display_name(self._bot_counter)

        bot = BotPlayer(bot_name, config)
        self._add_player(bot)

        payload = self.get_update_payload()
        out: list[tuple[Player, MsgType, object]] = []
        for p in self.players:
            out.append((p, MsgType.MESSAGE, [f"{bot.name} joined the lobby."]))
            out.append((p, MsgType.UPDATE_LOBBY, payload))
        return out

    def kick(self, requesting_player: Player, target_name: str) -> tuple[list[tuple[Player, MsgType, object]], Player | None]:
        if requesting_player != self.host:
            return [(requesting_player, MsgType.MESSAGE, ["Only host can kick players."])], None
        if self.live:
            return [(requesting_player, MsgType.MESSAGE, ["Cannot kick players after game started."])], None
        if target_name == requesting_player.name:
            return [(requesting_player, MsgType.MESSAGE, ["Host cannot kick themselves."])], None

        target = next((p for p in self.players if p.name == target_name), None)
        if target is None:
            return [(requesting_player, MsgType.MESSAGE, [f"Player '{target_name}' is not in the lobby."])], None

        self._remove_player(target)
        payload = self.get_update_payload()
        out: list[tuple[Player, MsgType, object]] = []
        for p in self.players:
            out.append((p, MsgType.MESSAGE, [f"{target.name} was kicked from the lobby."]))
            out.append((p, MsgType.UPDATE_LOBBY, payload))
        return out, target

    def change_side(self, player: Player, side_name: str | None) -> list[tuple[Player, MsgType, object]]:
        if self.live:
            return [(player, MsgType.MESSAGE, ["Cannot change sides after game started."])]
        if player not in self.players:
            return [(player, MsgType.MESSAGE, ["Player is not in the lobby."])]

        if side_name is None or str(side_name) == "":
            if player.side is None:
                return []
            self.sides_map.pop(player, None)
            player.side = None
            msg = f"{player.name} cleared their side."
        else:
            try:
                desired_side = Side(str(side_name))
            except ValueError:
                return [(player, MsgType.MESSAGE, [f"Invalid side: '{side_name}'."])]
            if desired_side not in self.game_def.sides:
                return [(player, MsgType.MESSAGE, [f"Side '{desired_side}' is not valid for this game."])]

            if self.sides_map.get(player) == desired_side:
                return []

            if any(p != player and side == desired_side for p, side in self.sides_map.items()):
                return [
                    (player, MsgType.MESSAGE, [f"Side '{desired_side}' is already taken."]),
                    (player, MsgType.UPDATE_LOBBY, self.get_update_payload()),
                ]

            self.sides_map[player] = desired_side
            player.side = desired_side
            msg = f"{player.name} chose {desired_side}."

        payload = self.get_update_payload()
        out: list[tuple[Player, MsgType, object]] = []
        for p in self.players:
            out.append((p, MsgType.MESSAGE, [msg]))
            out.append((p, MsgType.UPDATE_LOBBY, payload))
        return out

    def leave(self, player: Player) -> tuple[list[tuple[Player, MsgType, object]], bool]:
        if self.live and (self.session is None or self.session.result is None):
            return [(player, MsgType.MESSAGE, ["Cannot leave a live lobby."])], False

        self._remove_player(player)
        humans = self.human_players
        if humans:
            msgs = [f"{player.name} has left the lobby."]
            if player == self.host:
                self.host = humans[0]
                msgs.append(f"{self.host.name} is now host.")
            payload = self.get_update_payload()
            out: list[tuple[Player, MsgType, object]] = []
            for p in self.players:
                out.append((p, MsgType.MESSAGE, msgs))
                out.append((p, MsgType.UPDATE_LOBBY, payload))
            return out, False

        self._clear_bots()
        return [], True

    def disconnect_player(self, player: Player) -> tuple[list[tuple[Player, MsgType, object]], bool, bool]:
        """Returns (messages, should_add_to_disconnected, should_remove_lobby)."""
        if self.live:
            # Keep side and lobby reference so the player can reconnect to their seat
            if player in self.players:
                self.players.remove(player)
            self.disconnected_players.append(player)
            player.lobby = self
            if self.players:
                payload = self.get_update_payload()
                out: list[tuple[Player, MsgType, object]] = []
                for p in self.players:
                    out.append((p, MsgType.MESSAGE, [f"{player.name} has disconnected."]))
                    out.append((p, MsgType.UPDATE_LOBBY, payload))
                return out, True, False
            return [], False, True

        self._remove_player(player)
        humans = self.human_players
        if humans:
            msgs = [f"{player.name} has disconnected."]
            if player == self.host:
                self.host = humans[0]
                msgs.append(f"{self.host.name} is now host.")
            payload = self.get_update_payload()
            out = []
            for p in self.players:
                out.append((p, MsgType.MESSAGE, msgs))
                out.append((p, MsgType.UPDATE_LOBBY, payload))
            return out, False, False

        self._clear_bots()
        return [], False, True

    def reconnect_player(self, player: Player) -> list[tuple[Player, MsgType, object]]:
        out: list[tuple[Player, MsgType, object]] = []
        for p in self.players:
            if p != player:
                out.append((p, MsgType.MESSAGE, [f"{player.name} has reconnected."]))

        if player in self.disconnected_players:
            self.disconnected_players.remove(player)
        if player not in self.players:
            self.players.append(player)
        player.lobby = self
        if self.session is not None:
            seat_side = self.session.player_side(player)
            if seat_side is not None:
                player.side = seat_side
                self.sides_map[player] = seat_side
        if player.side is None:
            self._assign_side(player)

        out.append((player, MsgType.MESSAGE, [f"Reconnected to lobby {self.id}."]))
        out.append((player, MsgType.START_LOBBY, (str(self.type), str(player.side))))
        if self.session is not None:
            out.append((player, MsgType.GAME_STATE, self.session.snapshot(player)))
        return out

    def start(self, player: Player) -> list[tuple[Player, MsgType, object]]:
        if player != self.host:
            return [(player, MsgType.MESSAGE, ["Only host can start the game."])]
        if self.live:
            return [(player, MsgType.MESSAGE, ["Game already started."])]
        if self.player_count < self.size:
            return [(player, MsgType.MESSAGE, ["Lobby is not full."])]
        if any(p.side is None for p in self.players) or len({p.side for p in self.players}) < self.size:
            return [(player, MsgType.MESSAGE, ["All players must select a side before starting."])]

        seats = {p.side: p for p in self.players}
        self.session = GameSession(self.game_def, seats, self.options)
        self.live = True

        out: list[tuple[Player, MsgType, object]] = []
        for p in self.players:
            out.append((p, MsgType.MESSAGE, [f"Starting {self.type} lobby {self.id} as {p.side}."]))
            out.append((p, MsgType.START_LOBBY, (str(self.type), str(p.side))))
            out.append((p, MsgType.GAME_STATE, self.session.snapshot(p)))
        return out

    def make_move(self, player: Player, data) -> list[tuple[Player, MsgType, object]]:
        if not self.live or self.session is None:
            return [(player, MsgType.MESSAGE, ["Join or start a lobby first."])]

        if isinstance(data, dict) and "move" in data:
            move_dict = data["move"]
            ply = data.get("ply")
            simulated_moves = data.get("simulated_moves") if player.is_bot else None
        else:
            move_dict = data
            ply = None
            simulated_moves = None

        ok, payload = self.session.submit_move(player, move_dict, ply, simulated_moves=simulated_moves)
        if not ok:
            out = [(player, MsgType.MOVE_REJECTED, {"ply": payload["ply"], "reason": payload["reason"]})]
            if "snapshot" in payload:
                out.append((player, MsgType.GAME_STATE, payload["snapshot"]))
            return out

        out: list[tuple[Player, MsgType, object]] = []
        for seated in self.session.seats.values():
            out.append((seated, MsgType.GAME_UPDATE, payload))
            if payload["result"] is not None:
                out.append((seated, MsgType.GAME_OVER, payload["result"]))
                out.append((seated, MsgType.MESSAGE, [f"Game over: {self.session.result.describe()}"]))
        return out

    def resign(self, player: Player) -> list[tuple[Player, MsgType, object]]:
        if not self.live or self.session is None:
            return [(player, MsgType.MESSAGE, ["Game is not running."])]
        result = self.session.resign(player)
        if result is None:
            return [(player, MsgType.MESSAGE, ["Cannot resign."])]
        out: list[tuple[Player, MsgType, object]] = []
        for seated in self.session.seats.values():
            out.append((seated, MsgType.GAME_OVER, result.to_dict()))
            out.append((seated, MsgType.MESSAGE, [f"{player.name} resigned. {result.describe()}"]))
        return out
