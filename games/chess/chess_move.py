from dataclasses import dataclass
from typing import Optional

from games.base.move import Move, Position, pos_from_json

PROMOTION_NAMES = {"Q": "Queen", "R": "Rook", "B": "Bishop", "N": "Knight"}


@dataclass(frozen=True)
class ChessMove(Move):
    start: Position
    end: Position
    # "Q", "R", "B", "N" - plain string instead of a class, so it can be sent over the network
    promotion: Optional[str] = None

    def __post_init__(self):
        if self.promotion is not None and self.promotion not in PROMOTION_NAMES:
            raise ValueError(f"Invalid promotion piece: {self.promotion}")

    def to_dict(self) -> dict:
        data = {"start": list(self.start), "end": list(self.end)}
        if self.promotion:
            data["promotion"] = self.promotion
        return data

    @classmethod
    def from_dict(cls, data: dict) -> "ChessMove":
        return cls(pos_from_json(data["start"]), pos_from_json(data["end"]), data.get("promotion"))

    def input_path(self) -> tuple[Position, ...]:
        return (self.start, self.end)

    def label(self) -> str:
        return PROMOTION_NAMES.get(self.promotion, str(self))

    def __str__(self):
        def name(pos):
            return f"{chr(ord('a') + pos[1])}{8 - pos[0]}"
        return f"{name(self.start)}{name(self.end)}{(self.promotion or '').lower()}"
