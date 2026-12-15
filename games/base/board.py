from abc import ABC, abstractmethod
from enum import Enum

from games.base.move import Move
from games.base.result import GameResult
from shared.types import Side


class TileState(Enum):
    EMPTY = 0
    INVALID = 1  # outside of the board or occupied by own piece
    ENEMY = 2


class Board(ABC):
    """Common interface of every two player, zero-sum, turn based game.

    Used by:
      - the server (GameSession) to validate moves and detect the end of the game,
      - the bots (minimax / alpha-beta) to search the game tree,
      - the client to highlight legal moves.
    """
    sides: tuple[Side, ...] = (Side.WHITE, Side.BLACK)
    size: int = 8

    def __init__(self, options: dict | None = None):
        self.options = self.default_options() | (options or {})
        self.current_side: Side = self.sides[0]
        self.use_move_cache: bool = True
        self._legal_moves_cache: dict[Side, list[Move]] = {}
        self.board = self.create_board()

    # ---------- setup ----------
    @classmethod
    def default_options(cls) -> dict:
        return {}

    @abstractmethod
    def create_board(self) -> list[list]:
        pass

    # ---------- tiles ----------
    def in_bounds(self, row: int, col: int) -> bool:
        return 0 <= row < self.size and 0 <= col < self.size

    def check_tile(self, row: int, col: int, side: Side) -> TileState:
        if not self.in_bounds(row, col):
            return TileState.INVALID
        piece = self.board[row][col]
        if piece is None:
            return TileState.EMPTY
        if piece.side == side:
            return TileState.INVALID
        return TileState.ENEMY

    # ---------- moves ----------
    def invalidate_move_cache(self) -> None:
        self._legal_moves_cache.clear()

    @abstractmethod
    def generate_legal_moves(self, side: Side) -> list[Move]:
        pass

    def get_legal_moves(self, side: Side | None = None) -> list[Move]:
        target_side = side or self.current_side
        if not self.use_move_cache:
            return self.generate_legal_moves(target_side)
        if target_side not in self._legal_moves_cache:
            self._legal_moves_cache[target_side] = self.generate_legal_moves(target_side)
        return list(self._legal_moves_cache[target_side])

    def move_order_key(self, move: Move) -> float:
        """Score used when sorting moves before search (higher = searched first)."""
        return 0.0

    def is_legal(self, move: Move) -> bool:
        return move in self.get_legal_moves()

    @abstractmethod
    def make_move(self, move: Move):
        """Applies the move, switches current_side and returns undo data."""
        pass

    @abstractmethod
    def undo_move(self, undo_data) -> None:
        """Restores the exact state from before make_move."""
        pass

    # ---------- end of the game ----------
    @abstractmethod
    def get_result(self) -> GameResult | None:
        """None while the game is still going."""
        pass

    def is_game_over(self) -> bool:
        return self.get_result() is not None

    # ---------- bots ----------
    @abstractmethod
    def evaluate(self, side: Side) -> float:
        """Default heuristic, score from the `side` point of view."""
        pass

    # ---------- serialization ----------
    @abstractmethod
    def to_dict(self) -> dict:
        pass

    @classmethod
    @abstractmethod
    def from_dict(cls, data: dict) -> "Board":
        pass

