from games.base.result import GameResult
from games.registry import GameDefinition
from server.player import BotPlayer, Player
from shared.types import Side


class GameSession:
    def __init__(self, game_def: GameDefinition, seats: dict[Side, Player], options: dict | None = None):
        self.game_def = game_def
        self.seats = dict(seats)
        self.board = game_def.new_board(options)
        self.ply = 0
        self.last_move = None
        self.bot_simulated_moves: dict[Side, int] = {}
        self.result: GameResult | None = self.board.get_result()

    def player_side(self, player: Player) -> Side | None:
        for side, seated in self.seats.items():
            if seated == player:
                return side
        return None

    def current_actor(self) -> Player | None:
        if self.result is not None:
            return None
        return self.seats.get(self.board.current_side)

    def pending_bot(self) -> BotPlayer | None:
        actor = self.current_actor()
        if isinstance(actor, BotPlayer):
            return actor
        return None

    def submit_move(
        self,
        player: Player,
        move_dict: dict,
        ply: int | None = None,
        simulated_moves: int | None = None,
    ) -> tuple[bool, dict]:
        if self.result is not None:
            return False, {"ply": self.ply, "reason": "Game is already over."}

        mover_side = self.player_side(player)
        if mover_side is None:
            return False, {"ply": self.ply, "reason": "Player is not seated in this game."}

        if mover_side != self.board.current_side:
            return False, {"ply": self.ply, "reason": "Not your turn."}

        if ply is not None:
            try:
                expected_ply = int(ply)
            except (TypeError, ValueError):
                return False, {"ply": self.ply, "reason": "Invalid ply value."}
            if expected_ply != self.ply:
                return False, {"ply": self.ply, "reason": "Stale game state.", "snapshot": self.snapshot(player)}

        if not isinstance(move_dict, dict):
            return False, {"ply": self.ply, "reason": "Invalid move payload."}

        try:
            move = self.game_def.move_cls.from_dict(move_dict)
        except (KeyError, TypeError, ValueError) as error:
            return False, {"ply": self.ply, "reason": f"Invalid move format: {error}"}

        if not self.board.is_legal(move):
            return False, {"ply": self.ply, "reason": "Illegal move."}

        self.board.make_move(move)
        self.last_move = move
        self.ply += 1
        self.result = self.board.get_result()
        sim_count = int(simulated_moves) if simulated_moves is not None else None
        if sim_count is not None:
            self.bot_simulated_moves[mover_side] = sim_count

        return True, {
            "ply": self.ply,
            "move": move.to_dict(),
            "by": player.name,
            "side": mover_side,
            "next": self.board.current_side,
            "simulated_moves": sim_count,
            "result": self.result.to_dict() if self.result else None,
        }

    def resign(self, player: Player) -> GameResult | None:
        if self.result is not None:
            return None
        side = self.player_side(player)
        if side is None:
            return None
        self.result = GameResult(side.opponent(), "resignation")
        return self.result

    def snapshot(self, for_player: Player | None = None) -> dict:
        my_side = self.player_side(for_player) if for_player is not None else None
        return {
            "game_type": str(self.game_def.game_type),
            "options": dict(self.board.options),
            "my_side": str(my_side) if my_side else None,
            "players": {str(side): seated.name for side, seated in self.seats.items()},
            "bots": [str(side) for side, seated in self.seats.items() if seated.is_bot],
            "bot_simulated_moves": {str(side): count for side, count in self.bot_simulated_moves.items()},
            "board": self.board.to_dict(),
            "ply": self.ply,
            "last_move": self.last_move.to_dict() if self.last_move else None,
            "result": self.result.to_dict() if self.result else None,
        }
