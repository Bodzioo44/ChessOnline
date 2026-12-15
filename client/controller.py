from typing import Callable, Optional

from games.base.board import Board
from games.base.move import Move, Position
from games.base.result import GameResult
from games.registry import GameDefinition, get_game_definition
from shared.types import Side


class GameController:
    def __init__(self):
        self.game_def: Optional[GameDefinition] = None
        self.board: Optional[Board] = None
        self.my_side: Optional[Side] = None
        self.ply: int = 0
        self.result: Optional[GameResult] = None
        self.selected_path: list[Position] = []
        self.last_move_path: tuple[Position, ...] = ()
        self.awaiting_server: bool = False
        self.players: dict[str, str] = {}
        self.bot_sides: set[Side] = set()
        self.last_error: Optional[str] = None

    def load_state(self, state: dict):
        self.game_def = get_game_definition(state["game_type"])
        self.board = self.game_def.board_cls.from_dict(state["board"])
        my_side_name = state.get("my_side")
        self.my_side = Side(my_side_name) if my_side_name else None
        self.ply = int(state.get("ply", 0))
        self.result = GameResult.from_dict(state.get("result"))
        self.players = dict(state.get("players", {}))
        self.bot_sides = {Side(s) for s in state.get("bots", [])}
        last_move = state.get("last_move")
        self.last_move_path = (
            self.game_def.move_cls.from_dict(last_move).input_path() if last_move else ()
        )
        self.selected_path = []
        self.awaiting_server = False
        self.last_error = None

    def apply_update(self, update: dict) -> bool:
        if self.game_def is None or self.board is None:
            return False
        incoming_ply = int(update["ply"])
        if incoming_ply != self.ply + 1:
            return False
        move = self.game_def.move_cls.from_dict(update["move"])
        self.board.make_move(move)
        self.ply = incoming_ply
        self.last_move_path = move.input_path()
        self.result = GameResult.from_dict(update.get("result"))
        self.selected_path = []
        self.awaiting_server = False
        self.last_error = None
        return True

    def on_move_rejected(self, data: dict):
        self.awaiting_server = False
        self.selected_path = []
        self.last_error = data.get("reason", "Move rejected.")

    def on_game_over(self, result_dict: dict):
        self.result = GameResult.from_dict(result_dict)
        self.awaiting_server = False
        self.selected_path = []

    def is_my_turn(self) -> bool:
        return (
            self.board is not None
            and self.result is None
            and self.my_side is not None
            and self.my_side == self.board.current_side
            and not self.awaiting_server
        )

    def highlighted_squares(self) -> list[Position]:
        if not self.is_my_turn() or not self.selected_path:
            return []
        prefix = tuple(self.selected_path)
        targets: list[Position] = []
        seen: set[Position] = set()
        for move in self.board.get_legal_moves():
            path = move.input_path()
            if len(path) > len(prefix) and path[: len(prefix)] == prefix:
                nxt = path[len(prefix)]
                if nxt not in seen:
                    seen.add(nxt)
                    targets.append(nxt)
        return targets

    def handle_square_click(
        self,
        pos: Position,
        choose_option_cb: Optional[Callable[[list[Move]], Optional[Move]]] = None,
    ) -> Optional[dict]:
        if not self.is_my_turn() or self.board is None:
            return None
        if not self.board.in_bounds(*pos):
            return None

        legal_moves = self.board.get_legal_moves()

        if not self.selected_path:
            if any(move.input_path()[0] == pos for move in legal_moves):
                self.selected_path = [pos]
                self.last_error = None
            return None

        if pos == self.selected_path[-1]:
            if len(self.selected_path) == 1:
                self.selected_path = []
            else:
                self.selected_path.pop()
            return None

        next_prefix = tuple(self.selected_path) + (pos,)
        exact = [m for m in legal_moves if m.input_path() == next_prefix]
        continuations = [
            m for m in legal_moves
            if len(m.input_path()) > len(next_prefix) and m.input_path()[: len(next_prefix)] == next_prefix
        ]

        if continuations and not exact:
            self.selected_path.append(pos)
            return None

        if exact:
            if len(exact) == 1:
                chosen = exact[0]
            elif choose_option_cb is not None:
                chosen = choose_option_cb(exact)
            else:
                chosen = exact[0]

            if chosen is None:
                self.selected_path = []
                return None

            self.awaiting_server = True
            self.selected_path = []
            self.last_error = None
            return {"move": chosen.to_dict(), "ply": self.ply}

        if len(self.selected_path) == 1 and any(move.input_path()[0] == pos for move in legal_moves):
            self.selected_path = [pos]
        elif len(self.selected_path) == 1:
            self.selected_path = []
        return None

    def status_text(self) -> str:
        if self.board is None:
            return "Waiting for game state..."
        if self.result is not None:
            return f"Game over: {self.result.describe()}"
        if self.my_side is not None and self.my_side == self.board.current_side:
            text = "Your turn"
        elif self.board.current_side in self.bot_sides:
            text = f"{self.board.current_side.capitalize()}'s turn (bot thinking...)"
        else:
            text = f"{self.board.current_side.capitalize()}'s turn"
        if self.awaiting_server:
            text += " (sending...)"
        if hasattr(self.board, "is_in_check") and self.board.is_in_check(self.board.current_side):
            text += " - CHECK!"
        if self.last_error:
            text += f" | {self.last_error}"
        return text
