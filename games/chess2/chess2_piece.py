from core.piece import Piece
from Assets.constants import Player_Color, TileState

class Pawn(Piece):
    def __init__(self, row:int, col:int, color:Player_Color):
        super().__init__(row, col, color)
        self.weight = 1
        self.first_move = True

    def move_to(self, row:int, col:int):
        if self.first_move:
            self.first_move = False

        super().move_to(row, col)

    def get_possible_moves(self, board) -> list:
        possible_moves = []
        # Forward move
        if board.check_tile(self.row + self.direction[0], self.col, self.color) == TileState.EMPTY:
            possible_moves.append((self.row + self.direction[0], self.col))
            if self.first_move and board.check_tile(self.row + 2 * self.direction[0], self.col, self.color) == TileState.EMPTY:
                possible_moves.append((self.row + 2 * self.direction[0], self.col))

        # Capture moves
        if board.check_tile(self.row + self.direction[0], self.col - 1, self.color) == TileState.ENEMY:
            possible_moves.append((self.row + self.direction[0], self.col - 1))
        if board.check_tile(self.row + self.direction[0], self.col + 1, self.color) == TileState.ENEMY:
            possible_moves.append((self.row + self.direction[0], self.col + 1))

        # En Passant
        if board.en_passant_target:
            ep_row, ep_col = board.en_passant_target
            if self.row == ep_row and abs(self.col - ep_col) == 1:
                possible_moves.append((self.row + self.direction[0], ep_col))

        # Promotion
        for move in possible_moves:
            if move[0] == 0 or move[0] == 7:
                for promotion_piece in [Rook, Knight, Bishop, Queen]:
                    possible_moves.append((move[0], move[1], promotion_piece))
            possible_moves.remove(move)

        possible_moves.sort(key=lambda move: (move[0], move[1]))
        return possible_moves

    def assign_color_values(self):
        match self.color:
            case Player_Color.WHITE:
                self.direction = (-1, 0)
                self.img_path = 'Assets/img/white_pawn.png'
            case Player_Color.BLACK:
                self.direction = (1, 0)
                self.img_path = 'Assets/img/black_pawn.png'

class Rook(Piece):
    def __init__(self, row:int, col:int, color:Player_Color):
        super().__init__(row, col, color)
        self.weight = 5
        self.first_move = True
        self.directions = [(1, 0), (0, 1), (0, -1), (-1, 0)]

    def move_to(self, row:int, col:int):
        if self.first_move:
            self.first_move = False
        super().move_to(row, col)

    def assign_color_values(self):
        match self.color:
            case Player_Color.WHITE:
                self.img_path = 'Assets/img/white_rook.png'
            case Player_Color.BLACK:
                self.img_path = 'Assets/img/black_rook.png'

class Bishop(Piece):
    def __init__(self, row:int, col:int, color:Player_Color):
        super().__init__(row, col, color)
        self.weight = 3
        self.directions = [(1, 1), (1, -1), (-1, 1), (-1, -1)]

    def assign_color_values(self):
        match self.color:
            case Player_Color.WHITE:
                self.img_path = 'Assets/img/white_bishop.png'
            case Player_Color.BLACK:
                self.img_path = 'Assets/img/black_bishop.png'

class Queen(Piece):
    def __init__(self, row:int, col:int, color:Player_Color):
        super().__init__(row, col, color)
        self.weight = 9
        self.directions = [(1, 0), (0, 1), (0, -1), (-1, 0), (1, 1), (1, -1), (-1, 1), (-1, -1)]

    def assign_color_values(self):
        match self.color:
            case Player_Color.WHITE:
                self.img_path = 'Assets/img/white_queen.png'
            case Player_Color.BLACK:
                self.img_path = 'Assets/img/black_queen.png'

class Knight(Piece):
    def __init__(self, row:int, col:int, color:Player_Color):
        super().__init__(row, col, color)
        self.weight = 3
        self.directions = [(2, 1), (2, -1), (-2, 1), (-2, -1), (1, 2), (1, -2), (-1, 2), (-1, -2)]

    def get_possible_moves(self, board) -> list:
        possible_moves = []
        for direction in self.directions:
            new_row = self.row + direction[0]
            new_col = self.col + direction[1]
            tile_state = board.check_tile(new_row, new_col, self.color)
            if tile_state == TileState.INVALID:
                continue
            elif tile_state == TileState.EMPTY or tile_state == TileState.ENEMY:
                possible_moves.append((new_row, new_col))

        possible_moves.sort(key=lambda move: (move[0], move[1]))
        return possible_moves

    def assign_color_values(self):
        match self.color:
            case Player_Color.WHITE:
                self.img_path = 'Assets/img/white_knight.png'
            case Player_Color.BLACK:
                self.img_path = 'Assets/img/black_knight.png'

class King(Piece):
    def __init__(self, row:int, col:int, color:Player_Color):
        super().__init__(row, col, color)
        self.weight = 1000
        self.first_move = True
        self.directions = [(1, 0), (0, 1), (0, -1), (-1, 0), (1, 1), (1, -1), (-1, 1), (-1, -1)]

    def move_to(self, row:int, col:int):
        if self.first_move:
            self.first_move = False
        super().move_to(row, col)

    def get_possible_moves(self, board) -> list:
        possible_moves = []
        for direction in self.directions:
            new_row = self.row + direction[0]
            new_col = self.col + direction[1]
            tile_state = board.check_tile(new_row, new_col, self.color)
            if tile_state == TileState.INVALID:
                continue
            elif tile_state == TileState.EMPTY or tile_state == TileState.ENEMY:
                possible_moves.append((new_row, new_col))

        #castling
        if self.first_move:
            # short castling
            if board.check_tile(self.row, self.col + 1, self.color) == TileState.EMPTY and board.check_tile(self.row, self.col + 2, self.color) == TileState.EMPTY:
                rook = board.board[self.row][self.col + 3]
                if isinstance(rook, Rook) and rook.color == self.color and rook.first_move:
                    for col in range(self.col, self.col + 3):
                        if board.check_square_threatened(self.row, col, self.color):
                            break
                    else:
                        possible_moves.append((self.row, self.col + 2))
            # long castling
            if board.check_tile(self.row, self.col - 1, self.color) == TileState.EMPTY and board.check_tile(self.row, self.col - 2, self.color) == TileState.EMPTY and board.check_tile(self.row, self.col - 3, self.color) == TileState.EMPTY:
                rook = board.board[self.row][self.col - 4]
                if isinstance(rook, Rook) and rook.color == self.color and rook.first_move:
                    for col in range(self.col, self.col - 3, -1):
                        if board.check_square_threatened(self.row, col, self.color):
                            break
                    else:
                        possible_moves.append((self.row, self.col - 2))

        possible_moves.sort(key=lambda move: (move[0], move[1]))
        return possible_moves

    def assign_color_values(self):
        match self.color:
            case Player_Color.WHITE:
                self.img_path = 'Assets/img/white_king.png'
            case Player_Color.BLACK:
                self.img_path = 'Assets/img/black_king.png'