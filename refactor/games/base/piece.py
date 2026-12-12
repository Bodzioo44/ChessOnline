from games.base.board import TileState
from shared.types import Side


class Piece:
    """Base piece. Pieces only know their position, side and how they move.
    Images are chosen by the client renderers based on `symbol`."""
    symbol: str = "?"
    weight: float = 0
    # Sliding directions used by the default get_possible_moves
    directions: tuple[tuple[int, int], ...] = ()

    def __init__(self, row: int, col: int, side: Side):
        self.row = row
        self.col = col
        self.side = side

    def get_possible_moves(self, board) -> list[tuple[int, int]]:
        """Default sliding movement (rook, bishop, queen...): goes in every direction
        until it leaves the board, hits own piece, or captures an enemy piece."""
        possible_moves = []
        for d_row, d_col in self.directions:
            for i in range(1, board.size):
                new_row = self.row + d_row * i
                new_col = self.col + d_col * i
                tile_state = board.check_tile(new_row, new_col, self.side)
                if tile_state == TileState.INVALID:
                    break
                possible_moves.append((new_row, new_col))
                if tile_state == TileState.ENEMY:
                    break
        return possible_moves

    def move_to(self, row: int, col: int):
        self.row = row
        self.col = col

    def position(self) -> tuple[int, int]:
        return (self.row, self.col)

    # returns this instead of memory address
    def __repr__(self):
        return f"<{self.side} {self.__class__.__name__} at: {self.row}, {self.col}>"
