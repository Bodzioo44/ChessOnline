from dataclasses import dataclass
from typing import Optional

from games.base.piece import Piece
from games.chess.chess_move import ChessMove
from games.chess.chess_piece import Pawn, Rook


@dataclass
class MoveUndo:
    """Class to store all necesserary information to undo any move in chess"""
    # Main move
    move: ChessMove
    piece: Piece
    start_pos: tuple[int, int]
    end_pos: tuple[int, int]

    # Previous state
    en_passant_target: Optional[tuple[int, int]]
    previous_first_move: Optional[bool]

    # Captures
    captured_piece: Optional[Piece] = None

    # En passant
    en_passant_captured_piece: Optional[Pawn] = None

    # Castling
    castling_rook: Optional[Rook] = None
    castling_rook_start: Optional[tuple[int, int]] = None
    castling_rook_end: Optional[tuple[int, int]] = None

    # Promotion
    promoted_piece: Optional[Piece] = None
