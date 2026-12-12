"""Types shared by every layer (games, bots, server, client).

StrEnum values serialize to json directly and plain strings received
from the network still compare equal to the enum members.
"""
from enum import StrEnum


class GameType(StrEnum):
    CHESS = "chess"
    CHECKERS = "checkers"


class Side(StrEnum):
    WHITE = "white"
    BLACK = "black"

    def opponent(self) -> "Side":
        return Side.BLACK if self is Side.WHITE else Side.WHITE
