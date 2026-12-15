import unittest

from bots import AlphaBetaBot, BotConfig, MATE_SCORE, MinimaxBot, create_bot
from games.checkers import CheckersBoard
from games.chess import ChessBoard
from games.chess.chess_move import ChessMove
from games.chess.chess_piece import King, Pawn, Queen, Rook
from server.bot_worker import run_bot_job
from shared.types import Side


def tactical_chess_board() -> ChessBoard:
    board = ChessBoard()
    board._clear()
    board._place(King(7, 4, Side.WHITE, first_move=False))
    board._place(Queen(5, 3, Side.WHITE))
    board._place(Pawn(1, 0, Side.WHITE, first_move=False))
    board._place(King(0, 4, Side.BLACK, first_move=False))
    board._place(Queen(2, 3, Side.BLACK))
    board._place(Pawn(4, 4, Side.BLACK, first_move=False))
    board.current_side = Side.WHITE
    return board


def canonical_state(board: ChessBoard) -> dict:
    state = board.to_dict()
    state["pieces"] = sorted(
        state["pieces"],
        key=lambda p: (str(p["side"]), p["pos"], p["type"], p.get("first_move")),
    )
    return state


class TestBots(unittest.TestCase):
    def test_config_defaults_validation_and_factory(self):
        cfg = BotConfig()
        self.assertEqual(cfg.algorithm, "alphabeta")
        self.assertEqual(cfg.depth, 5)
        self.assertTrue(cfg.move_ordering)
        self.assertTrue(cfg.move_cache)
        self.assertTrue(cfg.randomize_moves)
        self.assertEqual(BotConfig.from_dict(cfg.to_dict()), cfg)
        self.assertEqual(cfg.display_name(1), "Bot#1 (alphabeta, d5)")

        with self.assertRaises(ValueError):
            BotConfig(depth=0)
        with self.assertRaises(ValueError):
            create_bot(BotConfig(algorithm="unknown"))

    def test_minimax_and_alphabeta_scores_match_and_alphabeta_prunes(self):
        board = tactical_chess_board()
        before = canonical_state(board)

        mm = MinimaxBot(BotConfig("minimax", depth=2, move_ordering=True, move_cache=True, randomize_moves=False))
        ab = AlphaBetaBot(BotConfig("alphabeta", depth=2, move_ordering=True, move_cache=True, randomize_moves=False))

        mm_res = mm.search(board, Side.WHITE)
        ab_res = ab.search(board, Side.WHITE)
        self.assertEqual(mm_res.score, ab_res.score)
        self.assertLess(ab_res.nodes, mm_res.nodes)
        self.assertEqual(canonical_state(board), before)

    def test_bot_finds_mate_in_one(self):
        board = ChessBoard()
        board._clear()
        board._place(King(2, 6, Side.WHITE, first_move=False))
        board._place(King(0, 7, Side.BLACK, first_move=False))
        board._place(Rook(7, 0, Side.WHITE, first_move=False))
        board.current_side = Side.WHITE

        res = AlphaBetaBot(BotConfig("alphabeta", depth=2, randomize_moves=False)).search(board, Side.WHITE)
        self.assertEqual(res.score, MATE_SCORE - 1)
        self.assertEqual(res.move, ChessMove((7, 0), (0, 0)))

    def test_search_toggles_and_randomness(self):
        board = tactical_chess_board()
        ordered = AlphaBetaBot(BotConfig("alphabeta", depth=3, move_ordering=True, randomize_moves=False)).search(board, Side.WHITE)
        unordered = AlphaBetaBot(BotConfig("alphabeta", depth=3, move_ordering=False, randomize_moves=False)).search(board, Side.WHITE)
        self.assertEqual(ordered.score, unordered.score)
        self.assertLess(ordered.nodes, unordered.nodes)

        def count_gen(cfg: BotConfig) -> int:
            b = ChessBoard()
            calls = 0
            orig = b.generate_legal_moves

            def wrapped(side):
                nonlocal calls
                calls += 1
                return orig(side)

            b.generate_legal_moves = wrapped
            AlphaBetaBot(cfg).search(b, Side.WHITE)
            return calls

        self.assertLess(
            count_gen(BotConfig("alphabeta", depth=2, move_cache=True, move_ordering=False, randomize_moves=False)),
            count_gen(BotConfig("alphabeta", depth=2, move_cache=False, move_ordering=False, randomize_moves=False)),
        )

        # Deterministic without randomize_moves or with fixed seed; varied when seed is None
        no_rand = {
            str(AlphaBetaBot(BotConfig("alphabeta", depth=1, randomize_moves=False)).search(ChessBoard(), Side.WHITE).move)
            for _ in range(8)
        }
        self.assertEqual(len(no_rand), 1)

        seeded = {
            str(MinimaxBot(BotConfig("minimax", depth=1, randomize_moves=True, seed=42)).search(ChessBoard(), Side.WHITE).move)
            for _ in range(6)
        }
        self.assertEqual(len(seeded), 1)

        varied = {
            str(AlphaBetaBot(BotConfig("alphabeta", depth=1, move_ordering=True, randomize_moves=True, seed=None)).search(ChessBoard(), Side.WHITE).move)
            for _ in range(15)
        }
        self.assertGreater(len(varied), 1)

    def test_run_bot_job_counts_simulated_moves(self):
        cfg = BotConfig("alphabeta", depth=1, move_ordering=False, move_cache=False, randomize_moves=False).to_dict()
        chess_res = run_bot_job("chess", ChessBoard().to_dict(), cfg)
        checkers_res = run_bot_job("checkers", CheckersBoard().to_dict(), cfg)
        self.assertEqual(chess_res["simulated_moves"], 20)
        self.assertEqual(checkers_res["simulated_moves"], 7)


if __name__ == "__main__":
    unittest.main()
