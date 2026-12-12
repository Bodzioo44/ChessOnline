from dataclasses import dataclass

from games.base.move import Move, Position, pos_from_json


@dataclass(frozen=True)
class CheckersMove(Move):
    """Quiet move or a single / multi jump capture.

    path     - start square, every landing square of a multi jump, end square
    captures - squares of the captured (skipped) pieces, in order
    """
    path: tuple[Position, ...]
    captures: tuple[Position, ...] = ()

    def __post_init__(self):
        if len(self.path) < 2:
            raise ValueError("CheckersMove path must have at least start and end positions")

    @property
    def start(self) -> Position:
        return self.path[0]

    @property
    def end(self) -> Position:
        return self.path[-1]

    def to_dict(self) -> dict:
        data = {"path": [list(p) for p in self.path]}
        if self.captures:
            data["captures"] = [list(c) for c in self.captures]
        return data

    @classmethod
    def from_dict(cls, data: dict) -> "CheckersMove":
        path = tuple(pos_from_json(p) for p in data["path"])
        captures = tuple(pos_from_json(c) for c in data.get("captures", ()))
        return cls(path=path, captures=captures)

    def input_path(self) -> tuple[Position, ...]:
        return self.path

    def format_with_size(self, board_size: int) -> str:
        separator = "x" if self.captures else "-"
        return separator.join(f"{chr(ord('a') + c)}{board_size - r}" for r, c in self.path)

    def __str__(self):
        return self.format_with_size(8)
