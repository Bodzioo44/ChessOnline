from games.base.board import Board, TileState
from games.base.result import GameResult
from games.checkers.checkers_move import CheckersMove
from games.checkers.checkers_piece import DIAGONALS, PIECE_TYPES, Peon, Queen
from games.checkers.move_undo import MoveUndo
from shared.types import Side

Position = tuple[int, int]

class CheckersBoard(Board):
    size = 8

    @classmethod
    def default_options(cls) -> dict:
        return {
            "extra_row": True,
            "mandatory_capture": False,
        }

    # -------------------------------setup------------------------
    def create_board(self):
        self._clear()
        rows_per_side = 3 if self.options["extra_row"] else 2
        for row in range(self.size):
            for col in range(self.size):
                if (row + col) % 2 == 0:
                    continue
                if row < rows_per_side:
                    self._place(Peon(row, col, Side.BLACK))
                elif row >= self.size - rows_per_side:
                    self._place(Peon(row, col, Side.WHITE))
        return self.board

    def _clear(self):
        self.board = [[None for _ in range(self.size)] for _ in range(self.size)]
        self.pieces = {Side.WHITE: [], Side.BLACK: []}
        self.invalidate_move_cache()

    def _place(self, piece):
        self.board[piece.row][piece.col] = piece
        self.pieces[piece.side].append(piece)

    def _remove(self, piece):
        self.board[piece.row][piece.col] = None
        self.pieces[piece.side].remove(piece)

    # ------------------------------moves-----------------------------------------------
    def generate_legal_moves(self, side: Side) -> list[CheckersMove]:
        quiet_moves = []
        jump_moves = []
        for piece in list(self.pieces[side]):
            start = piece.position()
            for target in piece.short_moves(self):
                quiet_moves.append(CheckersMove(path=(start, target)))
            if isinstance(piece, Peon):
                jump_moves.extend(self._peon_jumps(piece, start, (start,), (), frozenset()))
            else:
                jump_moves.extend(self._queen_jumps(piece, start, (start,), (), frozenset()))

        if jump_moves and self.options["mandatory_capture"]:
            return jump_moves
        return quiet_moves + jump_moves

    def _jump_tile(self, row: int, col: int, piece) -> TileState:
        """check_tile used during a multi jump - the square the jumping piece started from counts as empty."""
        if (row, col) == piece.position():
            return TileState.EMPTY
        return self.check_tile(row, col, piece.side)

    def _peon_jumps(self, piece: Peon, current: Position, path: tuple, captures: tuple, skipped: frozenset) -> list[CheckersMove]:
        """Recursive peon captures"""
        current_row, current_col = current
        # chain ends on the promotion row, the peon promotes there
        if len(path) > 1 and current_row == piece.promotion_row(self):
            return []
        moves = []
        for d_row, d_col in DIAGONALS:
            mid = (current_row + d_row, current_col + d_col)
            land = (current_row + 2 * d_row, current_col + 2 * d_col)
            if (self._jump_tile(*mid, piece) == TileState.ENEMY and mid not in skipped
                    and self._jump_tile(*land, piece) == TileState.EMPTY):
                new_path = path + (land,)
                new_captures = captures + (mid,)
                continuation = self._peon_jumps(piece, land, new_path, new_captures, skipped | {mid})
                if continuation:
                    moves.extend(continuation)
                else:
                    moves.append(CheckersMove(path=new_path, captures=new_captures))
        return moves

    def _queen_jumps(self, piece: Queen, current: Position, path: tuple, captures: tuple, skipped: frozenset) -> list[CheckersMove]:
        """Recursive queen captures"""
        current_row, current_col = current
        moves = []
        for d_row, d_col in DIAGONALS:
            i = 1
            while True:
                # middle square
                mid = (current_row + d_row * i, current_col + d_col * i)
                # jump square
                land = (current_row + d_row * (i + 1), current_col + d_col * (i + 1))
                mid_state = self._jump_tile(*mid, piece)
                if mid_state == TileState.EMPTY:
                    i += 1
                    continue
                if (mid_state == TileState.ENEMY and mid not in skipped
                        and self._jump_tile(*land, piece) == TileState.EMPTY):
                    new_path = path + (land,)
                    new_captures = captures + (mid,)
                    continuation = self._queen_jumps(piece, land, new_path, new_captures, skipped | {mid})
                    if continuation:
                        moves.extend(continuation)
                    else:
                        moves.append(CheckersMove(path=new_path, captures=new_captures))
                break
        return moves

    def make_move(self, move: CheckersMove) -> MoveUndo:
        start_row, start_col = move.start
        row, col = move.end
        piece = self.board[start_row][start_col]
        if piece is None:
            raise ValueError(f"No piece at {move.start}")

        undo = MoveUndo(move=move, piece=piece)

        # remove skipped pieces
        captured = []
        for cap_row, cap_col in move.captures:
            cap_piece = self.board[cap_row][cap_col]
            if cap_piece is None:
                raise ValueError(f"No piece to capture at {(cap_row, cap_col)}")
            captured.append(((cap_row, cap_col), cap_piece))
            self._remove(cap_piece)
        undo.captured_pieces = tuple(captured)

        self.board[start_row][start_col] = None
        # promotion
        if isinstance(piece, Peon) and row == piece.promotion_row(self):
            self.pieces[piece.side].remove(piece)
            queen = Queen(row, col, piece.side)
            undo.promoted_piece = queen
            self._place(queen)
        else:
            piece.move_to(row, col)
            self.board[row][col] = piece

        self.current_side = self.current_side.opponent()
        self.invalidate_move_cache()
        return undo

    def undo_move(self, undo_data: MoveUndo):
        start_row, start_col = undo_data.move.start
        row, col = undo_data.move.end
        piece = undo_data.piece

        if undo_data.promoted_piece is not None:
            self.pieces[piece.side].remove(undo_data.promoted_piece)
            self.pieces[piece.side].append(piece)
        self.board[row][col] = None
        self.board[start_row][start_col] = piece
        piece.move_to(start_row, start_col)

        for (cap_row, cap_col), cap_piece in undo_data.captured_pieces:
            cap_piece.move_to(cap_row, cap_col)
            self._place(cap_piece)

        self.current_side = self.current_side.opponent()
        self.invalidate_move_cache()

    # -------------------------------end of the game-----------------------------------
    def get_result(self) -> GameResult | None:
        if not self.pieces[self.current_side]:
            return GameResult(self.current_side.opponent(), "no_pieces")
        if not self.get_legal_moves():
            return GameResult(self.current_side.opponent(), "no_moves")
        return None

    # -------------------------------evaluation-----------------------------------
    def move_order_key(self, move: CheckersMove) -> float:
        """Prioritizes multi-jumps, captures, and peon promotions."""
        score = 0.0
        if move.captures:
            cap_value = sum(
                self.board[r][c].weight
                for r, c in move.captures
                if self.board[r][c] is not None
            )
            score += 100.0 + cap_value * 20.0 + len(move.captures) * 10.0
        mover = self.board[move.start[0]][move.start[1]]
        if isinstance(mover, Peon) and move.end[0] == mover.promotion_row(self):
            score += 50.0
        return score

    def evaluate(self, side: Side) -> float:
        own = sum(piece.weight for piece in self.pieces[side])
        enemy = sum(piece.weight for piece in self.pieces[side.opponent()])
        return own - enemy

    # -------------------------------serialization-----------------------------------
    def to_dict(self) -> dict:
        return {
            "pieces": [{"type": p.symbol, "side": p.side, "pos": [p.row, p.col]}
                       for side in self.pieces for p in self.pieces[side]],
            "current_side": self.current_side,
            "options": dict(self.options),
        }

    @classmethod
    def from_dict(cls, data: dict) -> "CheckersBoard":
        board = cls(data.get("options"))
        board._clear()
        for entry in data["pieces"]:
            row, col = entry["pos"]
            board._place(PIECE_TYPES[entry["type"]](row, col, Side(entry["side"])))
        board.current_side = Side(data["current_side"])
        board.invalidate_move_cache()
        return board
