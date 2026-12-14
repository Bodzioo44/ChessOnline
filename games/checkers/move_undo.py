from dataclasses import dataclass
from typing import Optional

from games.base.move import Position
from games.base.piece import Piece
from games.checkers.checkers_move import CheckersMove
from games.checkers.checkers_piece import Queen


@dataclass
class MoveUndo:
    """Class to store all necesserary information to undo any move in checkers"""
    move: CheckersMove
    piece: Piece
    captured_pieces: tuple[tuple[Position, Piece], ...] = ()
    promoted_piece: Optional[Queen] = None
