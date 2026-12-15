from bots.base import Bot, SearchResult
from games.base.board import Board
from shared.types import Side


class AlphaBetaBot(Bot):
    """Alpha-beta pruning using board make_move/undo_move."""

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
            alpha = float("-inf")
            beta = float("inf")
            best_move = legal_moves[0]
            best_score = float("-inf") if maximizing else float("inf")

            for move in legal_moves:
                undo = board.make_move(move)
                try:
                    score = self._alphabeta(board, side, self.config.depth - 1, alpha, beta, ply=1)
                finally:
                    board.undo_move(undo)
                if maximizing:
                    if score > best_score:
                        best_score = score
                        best_move = move
                    alpha = max(alpha, best_score)
                else:
                    if score < best_score:
                        best_score = score
                        best_move = move
                    beta = min(beta, best_score)
                if alpha >= beta:
                    break

            return SearchResult(move=best_move, score=best_score, nodes=self._nodes)
        finally:
            board.use_move_cache = prev_cache
            board.invalidate_move_cache()

    def _alphabeta(self, board: Board, root_side: Side, depth: int, alpha: float, beta: float, ply: int) -> float:
        self._nodes += 1
        result = board.get_result()
        if result is not None:
            return self._terminal_score(result, root_side, ply)
        if depth == 0:
            return board.evaluate(root_side)

        moves = self._prepare_moves(board, board.get_legal_moves())
        maximizing = board.current_side == root_side

        if maximizing:
            best_score = float("-inf")
            for move in moves:
                undo = board.make_move(move)
                try:
                    score = self._alphabeta(board, root_side, depth - 1, alpha, beta, ply + 1)
                finally:
                    board.undo_move(undo)
                if score > best_score:
                    best_score = score
                alpha = max(alpha, best_score)
                if alpha >= beta:
                    break
            return best_score

        best_score = float("inf")
        for move in moves:
            undo = board.make_move(move)
            try:
                score = self._alphabeta(board, root_side, depth - 1, alpha, beta, ply + 1)
            finally:
                board.undo_move(undo)
            if score < best_score:
                best_score = score
            beta = min(beta, best_score)
            if alpha >= beta:
                break
        return best_score
