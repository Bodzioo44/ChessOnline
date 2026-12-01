from dataclasses import dataclass
from typing import Optional, Type
from games.chess2.chess2_piece import *

@dataclass
class MoveUndo:
    """Class to store all necesserary information to undo any move in chess"""
    # Main move
    piece: Pawn | Rook | Knight | Bishop | Queen | King
    start_pos: tuple[int, int]
    end_pos: tuple[int, int]

    # Captures
    captured_piece: Optional[Pawn | Rook | Knight | Bishop | Queen | King] = None

    # Previous state
    en_passant_target: Optional[tuple[int, int]]
    previous_first_move: Optional[bool]

    # En passant
    en_passant_captured_piece: Optional[Pawn] = None

    # Castling
    castling_rook: Optional[Rook] = None
    castling_rook_start: Optional[tuple[int, int]] = None
