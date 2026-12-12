from abc import ABC, abstractmethod
from dataclasses import dataclass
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
    depth: int = 3
    seed: Optional[int] = None

    def __post_init__(self):
        self.algorithm = str(self.algorithm).lower()
        self.depth = int(self.depth)
        if self.depth < 1:
            raise ValueError("Bot depth must be >= 1")
        if self.seed is not None:
            self.seed = int(self.seed)

    def to_dict(self) -> dict:
        return {
            "algorithm": self.algorithm,
            "depth": self.depth,
            "seed": self.seed,
        }

    @classmethod
    def from_dict(cls, data: dict | None) -> "BotConfig":
        if not data:
            return cls()
        return cls(
            algorithm=data.get("algorithm", "alphabeta"),
            depth=data.get("depth", 3),
            seed=data.get("seed"),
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

    @abstractmethod
    def search(self, board: Board, side: Side) -> SearchResult:
        pass
