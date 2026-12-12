from dataclasses import dataclass
from typing import Optional

from shared.types import Side


@dataclass(frozen=True)
class GameResult:
    """Final result of the game. winner == None means a draw"""
    winner: Optional[Side]
    reason: str

    @property
    def is_draw(self) -> bool:
        return self.winner is None

    def to_dict(self) -> dict:
        return {"winner": self.winner, "reason": self.reason}

    @classmethod
    def from_dict(cls, data: dict | None) -> "GameResult | None":
        if not data:
            return None
        winner = Side(data["winner"]) if data.get("winner") else None
        return cls(winner, data["reason"])

    def describe(self) -> str:
        reason = self.reason.replace("_", " ")
        if self.winner is None:
            return f"Draw ({reason})"
        return f"{self.winner.capitalize()} wins ({reason})"
