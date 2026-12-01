from core.board import Board
from Assets.constants import Player_Color, TileState

from games.chess2.chess2_piece import *
from games.chess2.move_undo import MoveUndo
from typing import Optional, Type

class Chess2Board(Board):
    def __init__(self):
        super().__init__()
        self.en_passant_target = None

    def check_tile(self, row:int, col:int, color:Player_Color):
        if row < 0 or row > 7 or col < 0 or col > 7:
            return TileState.INVALID
        if self.board[row][col] == None:
            return TileState.EMPTY
        if self.board[row][col].color == color:
            return TileState.INVALID
        return TileState.ENEMY

    def check_square_threatened(self, row:int, col:int, color:Player_Color):
        for piece in self.white_pieces if color == Player_Color.BLACK else self.black_pieces:
            if (row, col) in piece.get_possible_moves(self):
                return True
        return False
    
    def undo_move(self, undo_data: MoveUndo):
        start_row, start_col = undo_data.start_pos
        end_row, end_col = undo_data.end_pos

        self.board[start_row][start_col] = undo_data.piece
        self.board[end_row][end_col] = undo_data.captured_piece

        if undo_data.captured_piece is not None:
            self.add_piece_to_list(undo_data.captured_piece)

        if undo_data.captured_piece is not None and undo_data.captured_piece.color == undo_data.piece.color:
            self.remove_piece_from_list(undo_data.captured_piece)

        self.en_passant_target = undo_data.en_passant_target
        if undo_data.previous_first_move is not None:
            undo_data.piece.first_move = undo_data.previous_first_move

        if undo_data.special_piece is not None:
            special_piece = undo_data.special_piece
            self.add_piece_to_list(special_piece)
            # restore pawn during en passant
            if isinstance(special_piece, Pawn):
                self.board[special_piece.row][special_piece.col] = special_piece
            # undo rook move during castling
            elif isinstance(special_piece, Rook):
                if special_piece.col > self.undo_data.piece.col:
                    self.board[special_piece.row][0] = special_piece
                else:
                    self.board[special_piece.row][7] = special_piece
                self.board[special_piece.row][special_piece.col] = None
                special_piece.move_to(special_piece.row, 0 if special_piece.col > undo_data.piece.col else 7)

        undo_data.piece.move_to(start_row, start_col)

    def undo_move(self, undo_data: MoveUndo):
        start_row, start_col = undo_data.start_pos
        end_row, end_col = undo_data.end_pos
        piece = undo_data.piece

        self.board[start_row][start_col] = undo_data.piece
        piece.move_to(start_row, start_col)

        if undo_data.captured_piece is not None:
            self.board[end_row][end_col] = undo_data.captured_piece
            self.add_piece_to_list(undo_data.captured_piece)
        else:
            self.board[end_row][end_col] = None

        self.en_passant_target = undo_data.en_passant_target
        if undo_data.previous_first_move is not None:
            undo_data.piece.first_move = undo_data.previous_first_move

        if self.board[end_row][end_col] is not None:
            self.remove_piece_from_list(self.board[end_row][end_col])
            self.board[end_row][end_col] = None

        if undo_data.en_passant_captured_piece is not None:
            ep_row, ep_col = undo_data.en_passant_captured_piece.position()
            if isinstance(undo_data.en_passant_captured_piece, Pawn):
                self.board[ep_row][ep_col] = undo_data.en_passant_captured_piece
                self.add_piece_to_list(undo_data.en_passant_captured_piece)

        if undo_data.castling_rook is not None:
            rook = undo_data.castling_rook
            rook_row, rook_col = undo_data.castling_rook_start
            self.board[rook_row][rook_col] = rook
            self.board[rook.row][rook.col] = None
            rook.move_to(rook_row, rook_col)




    def make_move(self, piece: Pawn | Rook | Knight | Bishop | Queen | King, pos:tuple[int, int, Optional[Type]]) -> MoveUndo:
        row, col = pos
        p_row, p_col = piece.position()

        move_undo = MoveUndo(
            piece=piece,
            start_pos = (p_row, p_col),
            end_pos = (row, col),

            captured_piece = None,

            en_passant_target = self.en_passant_target,
            previous_first_move = piece.first_mvoe if isinstance(piece, (Pawn, Rook, King)) else None,

            en_passant_captured_piece = None,

            castling_rook = None,
            castling_rook_start = None
        )

        # Castling
        if isinstance(piece, King) and abs(p_col - col) == 2:
            if col > p_col:  # Short castling
                move_undo.castling_rook = self.board[p_row][7]
                move_undo.castling_rook_start = (p_row, 7)

                rook = self.board[p_row][7]
                self.board[p_row][5] = rook
                self.board[p_row][7] = None
                rook.move_to(p_row, 5)
            else:  # Long castling
                move_undo.castling_rook = self.board[p_row][0]
                move_undo.castling_rook_start = (p_row, 0)

                rook = self.board[p_row][0]
                self.board[p_row][3] = rook
                self.board[p_row][0] = None
                rook.move_to(p_row, 3)
        
        if isinstance(piece, Pawn):
            # en passant
            if (p_row, col) == self.en_passant_target and self.board[row][col] is None:
                move_undo.en_passant_captured_piece = self.board[p_row][col]

                self.remove_piece_from_list(move_undo.en_passant_captured_piece)
                self.board[p_row][col] = None
            # promotion
            elif row == 0 or row == 7:
                self.remove_piece_from_list(piece)

                piece = pos[2](p_row, p_col, piece.color)
                self.board[p_row][p_col] = piece
                self.add_piece_to_list(piece)
            #long move
            if abs(p_row - row) == 2:
                self.en_passant_target = (row, col)
            else:
                self.en_passant_target = None
        else:
            self.en_passant_target = None

        self.board[p_row][p_col] = None
        self.board[row][col] = piece
        piece.move_to(row, col)

        return move_undo

        


    def get_legal_moves(self, color:Player_Color) -> list:
        legal_moves = []

        
    def add_piece_to_list(self, piece: Pawn | Rook | Knight | Bishop | Queen | King):
        if piece.color == Player_Color.WHITE:
            self.white_pieces.append(piece)
        else:
            self.black_pieces.append(piece)

    def remove_piece_from_list(self, piece: Pawn | Rook | Knight | Bishop | Queen | King):
        if piece.color == Player_Color.WHITE:
            self.white_pieces.remove(piece)
        else:
            self.black_pieces.remove(piece)

    def grab_tile(self, row:int, col:int):
        if row < 0 or row > 7 or col < 0 or col > 7:
            raise ValueError(f"Invalid tile coordinates: ({row}, {col})")
        return self.board[row][col]

    def create_board(self):
        self.white_pieces = []
        self.black_pieces = []
        self.board = [[None for _ in range(8)] for _ in range(8)]

        self.board[0][0] = Rook(0, 0, Player_Color.BLACK)
        self.board[0][1] = Knight(0, 1, Player_Color.BLACK)
        self.board[0][2] = Bishop(0, 2, Player_Color.BLACK)
        self.board[0][3] = Queen(0, 3, Player_Color.BLACK)
        self.board[0][4] = King(0, 4, Player_Color.BLACK)
        self.board[0][5] = Bishop(0, 5, Player_Color.BLACK)
        self.board[0][6] = Knight(0, 6, Player_Color.BLACK)
        self.board[0][7] = Rook(0, 7, Player_Color.BLACK)

        for i in range(8):
           self.board[1][i] = Pawn(1, i, Player_Color.BLACK)

        self.black_king = self.board[0][4]

        for i in range(8):
            self.black_pieces.append(self.board[1][i])
            self.black_pieces.append(self.board[0][i])

            

        self.board[7][0] = Rook(7, 0, Player_Color.WHITE)
        self.board[7][1] = Knight(7, 1, Player_Color.WHITE)
        self.board[7][2] = Bishop(7, 2, Player_Color.WHITE)
        self.board[7][3] = Queen(7, 3, Player_Color.WHITE)
        self.board[7][4] = King(7, 4, Player_Color.WHITE)
        self.board[7][5] = Bishop(7, 5, Player_Color.WHITE)
        self.board[7][6] = Knight(7, 6, Player_Color.WHITE)
        self.board[7][7] = Rook(7, 7, Player_Color.WHITE)

        for i in range(8):
           self.board[6][i] = Pawn(6, i, Player_Color.WHITE)
        
        self.white_king = self.board[7][4]
           
        for i in range(8):
            self.white_pieces.append(self.board[6][i])
            self.white_pieces.append(self.board[7][i])

        return self.board