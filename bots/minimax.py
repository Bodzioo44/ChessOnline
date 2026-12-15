from bots.base import Bot, SearchResult
from games.base.board import Board
from shared.types import Side


class MinimaxBot(Bot):
    """Minimax search using board make_move/undo_move."""

    def search(self, board: Board, side: Side) -> SearchResult:
        self._nodes = 0
        prev_cache = board.use_move_cache
        board.use_move_cache = self.config.move_cache
        board.invalidate_move_cache()
        try:
            legal_moves = board.get_legal_moves(side)
            if not legal_moves or board.is_game_over():
                raise ValueError("Cannot search from a position without legal moves")

            legal_moves = self._prepare_moves(board, legal_moves, is_root=True)

            self._nodes += 1
            maximizing = board.current_side == side
            best_move = legal_moves[0]
            best_score = float("-inf") if maximizing else float("inf")

            for move in legal_moves:
                undo = board.make_move(move)
                try:
                    score = self._minimax(board, side, self.config.depth - 1, ply=1)
                finally:
                    board.undo_move(undo)
                if maximizing:
                    if score > best_score:
                        best_score = score
                        best_move = move
                else:
                    if score < best_score:
                        best_score = score
                        best_move = move

            return SearchResult(move=best_move, score=best_score, nodes=self._nodes)
        finally:
            board.use_move_cache = prev_cache
            board.invalidate_move_cache()

    def _minimax(self, board: Board, root_side: Side, depth: int, ply: int) -> float:
        self._nodes += 1
        result = board.get_result()
        if result is not None:
            return self._terminal_score(result, root_side, ply)
        if depth == 0:
            return board.evaluate(root_side)

        moves = self._prepare_moves(board, board.get_legal_moves())
        maximizing = board.current_side == root_side
        best_score = float("-inf") if maximizing else float("inf")

        for move in moves:
            undo = board.make_move(move)
            try:
                score = self._minimax(board, root_side, depth - 1, ply + 1)
            finally:
                board.undo_move(undo)
            if maximizing:
                if score > best_score:
                    best_score = score
            else:
                if score < best_score:
                    best_score = score
        return best_score
