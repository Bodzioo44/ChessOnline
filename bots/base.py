from abc import ABC, abstractmethod
from dataclasses import dataclass
import random
from typing import Optional

from games.base.board import Board
from games.base.move import Move
from games.base.result import GameResult
from shared.types import Side

MATE_SCORE = 1000000

"""
In two-or-more-player sequential games, a ply is one turn taken by one of the players. 
The word is used to clarify what is meant when one might otherwise say "turn".

Source: trust me bro (Aka Wikipedia)
"""

@dataclass
class BotConfig:
    algorithm: str = "alphabeta"
    depth: int = 5
    seed: Optional[int] = None
    move_ordering: bool = True
    move_cache: bool = True
    randomize_moves: bool = True

    def __post_init__(self):
        self.algorithm = str(self.algorithm).lower()
        self.depth = int(self.depth)
        if self.depth < 1:
            raise ValueError("Bot depth must be >= 1")
        if self.seed is not None:
            self.seed = int(self.seed)
        self.move_ordering = bool(self.move_ordering)
        self.move_cache = bool(self.move_cache)
        self.randomize_moves = bool(self.randomize_moves)

    def to_dict(self) -> dict:
        return {
            "algorithm": self.algorithm,
            "depth": self.depth,
            "seed": self.seed,
            "move_ordering": self.move_ordering,
            "move_cache": self.move_cache,
            "randomize_moves": self.randomize_moves,
        }

    @classmethod
    def from_dict(cls, data: dict | None) -> "BotConfig":
        if not data:
            return cls()
        return cls(
            algorithm=data.get("algorithm", "alphabeta"),
            depth=data.get("depth", 5),
            seed=data.get("seed"),
            move_ordering=data.get("move_ordering", True),
            move_cache=data.get("move_cache", True),
            randomize_moves=data.get("randomize_moves", True),
        )

    def display_name(self, index: int) -> str:
        return f"Bot#{index} ({self.algorithm}, d{self.depth})"


@dataclass
class SearchResult:
    move: Move
    score: float
    nodes: int


class Bot(ABC):
    def __init__(self, config: BotConfig):
        self.config = config
        self._nodes = 0

    def _terminal_score(self, result: GameResult, root_side: Side, ply: int) -> float:
        if result.is_draw:
            return 0
        if result.winner == root_side:
            return MATE_SCORE - ply
        return -MATE_SCORE + ply

    def _prepare_moves(self, board: Board, moves: list[Move], is_root: bool = False) -> list[Move]:
        if is_root and self.config.randomize_moves:
            random.Random(self.config.seed).shuffle(moves)
        if self.config.move_ordering:
            moves.sort(key=board.move_order_key, reverse=True)
        return moves

    @abstractmethod
    def search(self, board: Board, side: Side) -> SearchResult:
        pass
