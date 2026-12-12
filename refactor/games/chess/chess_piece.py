from games.base.board import TileState
from games.base.piece import Piece
from shared.types import Side

ORTHOGONAL = ((1, 0), (0, 1), (0, -1), (-1, 0))
DIAGONAL = ((1, 1), (1, -1), (-1, 1), (-1, -1))
KNIGHT_JUMPS = ((2, 1), (2, -1), (-2, 1), (-2, -1), (1, 2), (1, -2), (-1, 2), (-1, -2))
PROMOTION_SYMBOLS = ("Q", "R", "B", "N")

# Pieces return pseudo-legal targets: (row, col) or (row, col, promotion_symbol)
# King safety is checked by ChessBoard.generate_legal_moves
class Pawn(Piece):
    symbol = "P"
    weight = 1

    def __init__(self, row: int, col: int, side: Side, first_move: bool = True):
        super().__init__(row, col, side)
        self.first_move = first_move
        self.direction = (-1, 0) if side == Side.WHITE else (1, 0)

    def move_to(self, row: int, col: int):
        self.first_move = False
        super().move_to(row, col)

    def promotion_row(self) -> int:
        return 0 if self.side == Side.WHITE else 7

    def get_possible_moves(self, board) -> list[tuple]:
        possible_moves = []
        forward = self.row + self.direction[0]
        # Forward move
        if board.check_tile(forward, self.col, self.side) == TileState.EMPTY:
            possible_moves.append((forward, self.col))
            double = self.row + 2 * self.direction[0]
            if self.first_move and board.check_tile(double, self.col, self.side) == TileState.EMPTY:
                possible_moves.append((double, self.col))

        # Capture moves
        for col in (self.col - 1, self.col + 1):
            if board.check_tile(forward, col, self.side) == TileState.ENEMY:
                possible_moves.append((forward, col))

        # En Passant (en_passant_target = position of the pawn that just made a double move)
        if board.en_passant_target:
            ep_row, ep_col = board.en_passant_target
            if self.row == ep_row and abs(self.col - ep_col) == 1:
                possible_moves.append((forward, ep_col))

        # Promotion
        result = []
        for move in possible_moves:
            if move[0] == self.promotion_row():
                result.extend((move[0], move[1], symbol) for symbol in PROMOTION_SYMBOLS)
            else:
                result.append(move)
        return result


class Rook(Piece):
    symbol = "R"
    weight = 5
    directions = ORTHOGONAL

    def __init__(self, row: int, col: int, side: Side, first_move: bool = True):
        super().__init__(row, col, side)
        self.first_move = first_move

    def move_to(self, row: int, col: int):
        self.first_move = False
        super().move_to(row, col)


class Bishop(Piece):
    symbol = "B"
    weight = 3
    directions = DIAGONAL


class Queen(Piece):
    symbol = "Q"
    weight = 9
    directions = ORTHOGONAL + DIAGONAL


class Knight(Piece):
    symbol = "N"
    weight = 3
    directions = KNIGHT_JUMPS

    def get_possible_moves(self, board) -> list[tuple]:
        possible_moves = []
        for d_row, d_col in self.directions:
            new_row, new_col = self.row + d_row, self.col + d_col
            if board.check_tile(new_row, new_col, self.side) != TileState.INVALID:
                possible_moves.append((new_row, new_col))
        return possible_moves


class King(Piece):
    symbol = "K"
    weight = 1000
    directions = ORTHOGONAL + DIAGONAL

    def __init__(self, row: int, col: int, side: Side, first_move: bool = True):
        super().__init__(row, col, side)
        self.first_move = first_move

    def move_to(self, row: int, col: int):
        self.first_move = False
        super().move_to(row, col)

    def get_possible_moves(self, board) -> list[tuple]:
        possible_moves = []
        for d_row, d_col in self.directions:
            new_row, new_col = self.row + d_row, self.col + d_col
            if board.check_tile(new_row, new_col, self.side) != TileState.INVALID:
                possible_moves.append((new_row, new_col))

        # castling
        if self.first_move:
            enemy = self.side.opponent()
            # (rook column, squares that must be empty, squares the king stands on / passes through)
            for rook_col, empty_cols, king_path in ((7, (5, 6), (4, 5, 6)), (0, (1, 2, 3), (4, 3, 2))):
                rook = board.board[self.row][rook_col]
                if not (isinstance(rook, Rook) and rook.side == self.side and rook.first_move):
                    continue
                if any(board.check_tile(self.row, col, self.side) != TileState.EMPTY for col in empty_cols):
                    continue
                if any(board.is_square_attacked(self.row, col, enemy) for col in king_path):
                    continue
                possible_moves.append((self.row, king_path[-1]))
        return possible_moves


PIECE_TYPES = {cls.symbol: cls for cls in (Pawn, Rook, Knight, Bishop, Queen, King)}
