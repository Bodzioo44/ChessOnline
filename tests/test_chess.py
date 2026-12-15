import unittest

from games.chess import ChessBoard, ChessMove
from games.chess.chess_piece import Bishop, King, Knight, Pawn, Queen, Rook
from shared.types import Side


def empty_chess_board(side: Side = Side.WHITE) -> ChessBoard:
    board = ChessBoard()
    board._clear()
    board.current_side = side
    board.en_passant_target = None
    return board


def canonical_state(board: ChessBoard) -> dict:
    state = board.to_dict()
    state["pieces"] = sorted(
        state["pieces"],
        key=lambda p: (str(p["side"]), p["pos"], p["type"], p.get("first_move")),
    )
    return state


class TestChessRules(unittest.TestCase):
    def test_starting_position_has_20_legal_moves(self):
        board = ChessBoard()
        self.assertEqual(len(board.get_legal_moves(Side.WHITE)), 20)
        self.assertIsNone(board.get_result())

    def test_castling_allowed_and_blocked_conditions(self):
        board = empty_chess_board(Side.WHITE)
        w_king = King(7, 4, Side.WHITE, first_move=True)
        k_rook = Rook(7, 7, Side.WHITE, first_move=True)
        q_rook = Rook(7, 0, Side.WHITE, first_move=True)
        b_king = King(0, 4, Side.BLACK, first_move=True)
        for p in (w_king, k_rook, q_rook, b_king):
            board._place(p)

        moves = board.get_legal_moves(Side.WHITE)
        self.assertIn(ChessMove((7, 4), (7, 6)), moves)
        self.assertIn(ChessMove((7, 4), (7, 2)), moves)

        # Attacking transit square f1 blocks kingside castling only
        board._place(Rook(0, 5, Side.BLACK, first_move=False))
        board.invalidate_move_cache()
        moves = board.get_legal_moves(Side.WHITE)
        self.assertNotIn(ChessMove((7, 4), (7, 6)), moves)
        self.assertIn(ChessMove((7, 4), (7, 2)), moves)

        # Putting king in check blocks both castlings
        board._place(Rook(0, 4, Side.BLACK, first_move=False))
        board.invalidate_move_cache()
        moves = board.get_legal_moves(Side.WHITE)
        self.assertNotIn(ChessMove((7, 4), (7, 6)), moves)
        self.assertNotIn(ChessMove((7, 4), (7, 2)), moves)

        # Moving rook disables its castling side
        board2 = empty_chess_board(Side.WHITE)
        board2._place(King(7, 4, Side.WHITE, first_move=True))
        board2._place(Rook(7, 7, Side.WHITE, first_move=False))
        board2._place(King(0, 4, Side.BLACK, first_move=True))
        self.assertNotIn(ChessMove((7, 4), (7, 6)), board2.get_legal_moves(Side.WHITE))

    def test_en_passant_capture_expiry_and_undo(self):
        board = empty_chess_board(Side.WHITE)
        board._place(King(7, 4, Side.WHITE, first_move=False))
        board._place(King(0, 4, Side.BLACK, first_move=False))
        board._place(Pawn(3, 4, Side.WHITE, first_move=False))
        board._place(Pawn(1, 3, Side.BLACK, first_move=True))

        board.make_move(ChessMove((7, 4), (7, 5)))
        board.make_move(ChessMove((1, 3), (3, 3)))
        ep_move = ChessMove((3, 4), (2, 3))
        self.assertIn(ep_move, board.get_legal_moves(Side.WHITE))

        before = board.to_dict()
        undo = board.make_move(ep_move)
        self.assertIsNone(board.board[3][3])
        self.assertIsNotNone(board.board[2][3])
        board.undo_move(undo)
        self.assertEqual(board.to_dict(), before)

        # Passing up en passant expires the opportunity
        board.make_move(ChessMove((7, 5), (7, 4)))
        board.make_move(ChessMove((0, 4), (0, 5)))
        self.assertNotIn(ep_move, board.get_legal_moves(Side.WHITE))

    def test_promotion_generates_four_variants_and_promoted_rook_cannot_castle(self):
        board = empty_chess_board(Side.WHITE)
        board._place(King(7, 4, Side.WHITE, first_move=False))
        board._place(King(0, 4, Side.BLACK, first_move=False))
        board._place(Pawn(1, 0, Side.WHITE, first_move=False))

        promos = [m for m in board.get_legal_moves() if m.start == (1, 0) and m.end == (0, 0)]
        self.assertEqual({m.promotion for m in promos}, {"Q", "R", "B", "N"})

        board.make_move(ChessMove((1, 0), (0, 0), "R"))
        promoted = board.board[0][0]
        self.assertIsInstance(promoted, Rook)
        self.assertFalse(promoted.first_move)

    def test_pinned_piece_cannot_expose_own_king(self):
        board = empty_chess_board(Side.WHITE)
        board._place(King(7, 4, Side.WHITE, first_move=False))
        board._place(Rook(6, 4, Side.WHITE, first_move=False))
        board._place(King(0, 0, Side.BLACK, first_move=False))
        board._place(Rook(0, 4, Side.BLACK, first_move=False))

        rook_moves = [m for m in board.get_legal_moves() if m.start == (6, 4)]
        self.assertTrue(all(m.end[1] == 4 for m in rook_moves))

    def test_checkmate_and_stalemate(self):
        # Fool's Mate
        board = ChessBoard()
        for move in (
            ChessMove((6, 5), (5, 5)),
            ChessMove((1, 4), (3, 4)),
            ChessMove((6, 6), (4, 6)),
            ChessMove((0, 3), (4, 7)),
        ):
            board.make_move(move)
        res = board.get_result()
        self.assertIsNotNone(res)
        self.assertEqual(res.winner, Side.BLACK)
        self.assertEqual(res.reason, "checkmate")

        # Stalemate
        stale = empty_chess_board(Side.BLACK)
        stale._place(King(0, 7, Side.BLACK, first_move=False))
        stale._place(King(2, 6, Side.WHITE, first_move=False))
        stale._place(Queen(1, 5, Side.WHITE))
        res_stale = stale.get_result()
        self.assertIsNotNone(res_stale)
        self.assertIsNone(res_stale.winner)
        self.assertTrue(res_stale.is_draw)
        self.assertEqual(res_stale.reason, "stalemate")

    def test_make_undo_and_serialization_round_trip(self):
        board = empty_chess_board(Side.WHITE)
        board._place(King(7, 4, Side.WHITE, first_move=True))
        board._place(Rook(7, 7, Side.WHITE, first_move=True))
        board._place(Pawn(1, 0, Side.WHITE, first_move=False))
        board._place(Queen(5, 3, Side.WHITE))
        board._place(King(0, 4, Side.BLACK, first_move=True))
        board._place(Pawn(2, 3, Side.BLACK, first_move=False))

        for move in (
            ChessMove((7, 4), (7, 6)),
            ChessMove((5, 3), (2, 3)),
            ChessMove((1, 0), (0, 0), "Q"),
        ):
            before = canonical_state(board)
            undo = board.make_move(move)
            board.undo_move(undo)
            self.assertEqual(canonical_state(board), before)

        restored = ChessBoard.from_dict(board.to_dict())
        self.assertEqual(restored.to_dict(), board.to_dict())

        bad = board.to_dict()
        bad["pieces"] = [p for p in bad["pieces"] if p["type"] != "K"]
        with self.assertRaises(ValueError):
            ChessBoard.from_dict(bad)

    def test_move_cache_and_move_order_key(self):
        board = empty_chess_board(Side.WHITE)
        board._place(King(7, 4, Side.WHITE, first_move=False))
        board._place(King(0, 4, Side.BLACK, first_move=False))
        board._place(Queen(5, 3, Side.WHITE))
        board._place(Pawn(1, 0, Side.WHITE, first_move=False))
        board._place(Queen(2, 3, Side.BLACK))

        moves = board.get_legal_moves()
        count = len(moves)
        moves.clear()
        self.assertEqual(len(board.get_legal_moves()), count)

        cap_q = ChessMove((5, 3), (2, 3))
        promo_q = ChessMove((1, 0), (0, 0), "Q")
        quiet_k = ChessMove((7, 4), (7, 5))
        self.assertGreater(board.move_order_key(cap_q), board.move_order_key(promo_q))
        self.assertGreater(board.move_order_key(promo_q), board.move_order_key(quiet_k))
        self.assertEqual(board.move_order_key(quiet_k), 0.0)


if __name__ == "__main__":
    unittest.main()
