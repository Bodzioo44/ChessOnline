from games.base.board import Board
from games.base.result import GameResult
from games.chess.chess_move import ChessMove
from games.chess.chess_piece import (
    DIAGONAL, KNIGHT_JUMPS, ORTHOGONAL, PIECE_TYPES,
    King, Pawn, Rook, Bishop, Queen, Knight,
)
from games.chess.move_undo import MoveUndo
from shared.types import Side


class ChessBoard(Board):
    size = 8

    def __init__(self, options: dict | None = None):
        self.en_passant_target = None
        super().__init__(options)

    # ---------------------setup--------------------------------------------------------------
    def create_board(self):
        self._clear()
        back_rank = (Rook, Knight, Bishop, Queen, King, Bishop, Knight, Rook)
        for side, pawn_row, back_row in ((Side.BLACK, 1, 0), (Side.WHITE, 6, 7)):
            for col, piece_cls in enumerate(back_rank):
                self._place(piece_cls(back_row, col, side))
                self._place(Pawn(pawn_row, col, side))
        return self.board

    def _clear(self):
        self.board = [[None for _ in range(8)] for _ in range(8)]
        self.pieces = {Side.WHITE: [], Side.BLACK: []}
        self.kings = {}
        self.invalidate_move_cache()

    def _place(self, piece):
        self.board[piece.row][piece.col] = piece
        self.add_piece_to_list(piece)

    def add_piece_to_list(self, piece):
        self.pieces[piece.side].append(piece)
        if isinstance(piece, King):
            self.kings[piece.side] = piece

    def remove_piece_from_list(self, piece):
        self.pieces[piece.side].remove(piece)

    # ---------------------attacks------------------------------------------------------------
    def is_square_attacked(self, row: int, col: int, by_side: Side) -> bool:
        # pawns
        pawn_row = row + 1 if by_side == Side.WHITE else row - 1
        if 0 <= pawn_row < 8:
            for pawn_col in (col - 1, col + 1):
                if 0 <= pawn_col < 8:
                    piece = self.board[pawn_row][pawn_col]
                    if piece is not None and piece.side == by_side and piece.symbol == "P":
                        return True
        # knights
        for d_row, d_col in KNIGHT_JUMPS:
            r, c = row + d_row, col + d_col
            if 0 <= r < 8 and 0 <= c < 8:
                piece = self.board[r][c]
                if piece is not None and piece.side == by_side and piece.symbol == "N":
                    return True
        # rook / bishop / queen, and king at distance 1
        for directions, sliders in ((ORTHOGONAL, ("R", "Q")), (DIAGONAL, ("B", "Q"))):
            for d_row, d_col in directions:
                r, c = row + d_row, col + d_col
                distance = 1
                while 0 <= r < 8 and 0 <= c < 8:
                    piece = self.board[r][c]
                    if piece is not None:
                        if piece.side == by_side and (piece.symbol in sliders or (distance == 1 and piece.symbol == "K")):
                            return True
                        break
                    r += d_row
                    c += d_col
                    distance += 1
        return False

    def is_in_check(self, side: Side) -> bool:
        king = self.kings[side]
        return self.is_square_attacked(king.row, king.col, side.opponent())

    # ---------------------moves------------------------------------------------------------
    def generate_legal_moves(self, side: Side) -> list[ChessMove]:
        """Pseudo-legal piece moves filtered by own king safety (make -> check -> undo)."""
        legal_moves = []
        enemy = side.opponent()
        king = self.kings[side]
        for piece in list(self.pieces[side]):
            start = (piece.row, piece.col)
            for target in piece.get_possible_moves(self):
                move = ChessMove(start, (target[0], target[1]), target[2] if len(target) == 3 else None)
                undo = self._apply(move)
                if not self.is_square_attacked(king.row, king.col, enemy):
                    legal_moves.append(move)
                self._revert(undo)
        return legal_moves

    def make_move(self, move: ChessMove) -> MoveUndo:
        if self.board[move.start[0]][move.start[1]] is None:
            raise ValueError(f"No piece at {move.start}")
        undo = self._apply(move)
        self.current_side = self.current_side.opponent()
        self.invalidate_move_cache()
        return undo

    def undo_move(self, undo_data: MoveUndo):
        self._revert(undo_data)
        self.current_side = self.current_side.opponent()
        self.invalidate_move_cache()

    def _apply(self, move: ChessMove) -> MoveUndo:
        """Board mechanics only (no turn switch), used directly by legality checks."""
        p_row, p_col = move.start
        row, col = move.end
        board = self.board
        piece = board[p_row][p_col]

        move_undo = MoveUndo(
            move=move,
            piece=piece,
            start_pos=(p_row, p_col),
            end_pos=(row, col),
            en_passant_target=self.en_passant_target,
            previous_first_move=getattr(piece, "first_move", None),
        )

        # Normal capture
        captured = board[row][col]
        if captured is not None:
            move_undo.captured_piece = captured
            self.remove_piece_from_list(captured)

        # Castling
        if isinstance(piece, King) and abs(p_col - col) == 2:
            rook_start_col, rook_end_col = (7, 5) if col > p_col else (0, 3)
            rook = board[p_row][rook_start_col]
            move_undo.castling_rook = rook
            move_undo.castling_rook_start = (p_row, rook_start_col)
            move_undo.castling_rook_end = (p_row, rook_end_col)
            board[p_row][rook_start_col] = None
            board[p_row][rook_end_col] = rook
            rook.move_to(p_row, rook_end_col)

        if isinstance(piece, Pawn):
            # en passant
            if (p_row, col) == self.en_passant_target and captured is None and p_col != col:
                ep_pawn = board[p_row][col]
                move_undo.en_passant_captured_piece = ep_pawn
                self.remove_piece_from_list(ep_pawn)
                board[p_row][col] = None
            # long move
            self.en_passant_target = (row, col) if abs(p_row - row) == 2 else None
        else:
            self.en_passant_target = None

        board[p_row][p_col] = None
        # promotion
        if move.promotion:
            self.remove_piece_from_list(piece)
            new_piece = PIECE_TYPES[move.promotion](row, col, piece.side)
            if hasattr(new_piece, "first_move"):
                new_piece.first_move = False  # promoted rook can't castle
            move_undo.promoted_piece = new_piece
            board[row][col] = new_piece
            self.add_piece_to_list(new_piece)
        else:
            board[row][col] = piece
            piece.move_to(row, col)

        return move_undo

    def _revert(self, undo_data: MoveUndo):
        start_row, start_col = undo_data.start_pos
        end_row, end_col = undo_data.end_pos
        board = self.board
        piece = undo_data.piece

        if undo_data.promoted_piece is not None:
            self.remove_piece_from_list(undo_data.promoted_piece)
            self.add_piece_to_list(piece)

        board[end_row][end_col] = None
        board[start_row][start_col] = piece
        piece.row, piece.col = start_row, start_col
        if undo_data.previous_first_move is not None:
            piece.first_move = undo_data.previous_first_move

        if undo_data.captured_piece is not None:
            board[end_row][end_col] = undo_data.captured_piece
            self.add_piece_to_list(undo_data.captured_piece)

        if undo_data.en_passant_captured_piece is not None:
            ep_pawn = undo_data.en_passant_captured_piece
            board[ep_pawn.row][ep_pawn.col] = ep_pawn
            self.add_piece_to_list(ep_pawn)

        if undo_data.castling_rook is not None:
            rook = undo_data.castling_rook
            board[undo_data.castling_rook_end[0]][undo_data.castling_rook_end[1]] = None
            board[undo_data.castling_rook_start[0]][undo_data.castling_rook_start[1]] = rook
            rook.row, rook.col = undo_data.castling_rook_start
            rook.first_move = True

        self.en_passant_target = undo_data.en_passant_target

    # ----------------------end of the game--------------------------------------------------------
    def get_result(self) -> GameResult | None:
        if not self.get_legal_moves():
            if self.is_in_check(self.current_side):
                return GameResult(self.current_side.opponent(), "checkmate")
            return GameResult(None, "stalemate")
        return None

    # -----------------------bots--------------------------------------------------------
    def move_order_key(self, move: ChessMove) -> float:
        score = 0.0
        mover = self.board[move.start[0]][move.start[1]]
        victim = self.board[move.end[0]][move.end[1]]
        if victim is not None:
            score += 100.0 + victim.weight * 10.0 - (mover.weight if mover else 0.0)
        elif mover is not None and mover.symbol == "P" and move.start[1] != move.end[1]:
            score += 100.0 + 10.0 - mover.weight
        if move.promotion:
            score += {"Q": 90.0, "R": 50.0, "B": 30.0, "N": 30.0}.get(move.promotion, 0.0)
        return score

    def evaluate(self, side: Side) -> float:
        """Material balance using piece weights."""
        own = sum(piece.weight for piece in self.pieces[side])
        enemy = sum(piece.weight for piece in self.pieces[side.opponent()])
        return own - enemy

    # -----------------------serialization--------------------------------------------------------
    def to_dict(self) -> dict:
        pieces = []
        for side in self.pieces:
            for p in self.pieces[side]:
                entry = {"type": p.symbol, "side": p.side, "pos": [p.row, p.col]}
                if hasattr(p, "first_move"):
                    entry["first_move"] = p.first_move
                pieces.append(entry)
        return {
            "pieces": pieces,
            "current_side": self.current_side,
            "en_passant_target": list(self.en_passant_target) if self.en_passant_target else None,
            "options": dict(self.options),
        }

    @classmethod
    def from_dict(cls, data: dict) -> "ChessBoard":
        board = cls(data.get("options"))
        board._clear()
        for entry in data["pieces"]:
            row, col = entry["pos"]
            piece = PIECE_TYPES[entry["type"]](row, col, Side(entry["side"]))
            if "first_move" in entry:
                piece.first_move = entry["first_move"]
            board._place(piece)
        board.current_side = Side(data["current_side"])
        board.en_passant_target = tuple(data["en_passant_target"]) if data.get("en_passant_target") else None
        board._validate_kings()
        board.invalidate_move_cache()
        return board

    def _validate_kings(self):
        for side in self.sides:
            if side not in self.kings:
                raise ValueError(f"Position without {side} king")
