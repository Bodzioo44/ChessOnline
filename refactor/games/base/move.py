from abc import ABC, abstractmethod

Position = tuple[int, int]


def pos_from_json(value) -> Position:
    row, col = value
    return (int(row), int(col))


class Move(ABC):
    """Base class of every game move.
    A move is the only thing sent over the network during the game,
    """

    @abstractmethod
    def to_dict(self) -> dict:
        pass

    @classmethod
    @abstractmethod
    def from_dict(cls, data: dict) -> "Move":
        pass

    @abstractmethod
    def input_path(self) -> tuple[Position, ...]:
        """Squares the user has to click to make this move (used by the generic GUI controller).
        Chess: (start, end), checkers: every landing square of a multi jump."""
        pass

    def label(self) -> str:
        """Short text used to distinguish moves sharing the same input path (for example promotions)."""
        return str(self)
