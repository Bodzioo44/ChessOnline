from games.base.board import TileState
from games.base.piece import Piece
from shared.types import Side

DIAGONALS = ((1, 1), (-1, 1), (1, -1), (-1, -1))


class Peon(Piece):
    symbol = "P"
    weight = 1
    directions = DIAGONALS

    def forward(self) -> int:
        return -1 if self.side == Side.WHITE else 1

    def promotion_row(self, board) -> int:
        return 0 if self.side == Side.WHITE else board.size - 1

    def short_moves(self, board) -> list[tuple[int, int]]:
        moves = []
        row = self.row + self.forward()
        for col in (self.col + 1, self.col - 1):
            if board.check_tile(row, col, self.side) == TileState.EMPTY:
                moves.append((row, col))
        return moves


class Queen(Piece):
    symbol = "Q"
    weight = 1.5
    directions = DIAGONALS

    def short_moves(self, board) -> list[tuple[int, int]]:
        moves = []
        for d_row, d_col in self.directions:
            i = 1
            while board.check_tile(self.row + d_row * i, self.col + d_col * i, self.side) == TileState.EMPTY:
                moves.append((self.row + d_row * i, self.col + d_col * i))
                i += 1
        return moves


PIECE_TYPES = {cls.symbol: cls for cls in (Peon, Queen)}
