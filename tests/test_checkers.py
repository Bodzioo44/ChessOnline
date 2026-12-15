import unittest

from games.checkers import CheckersBoard, CheckersMove
from games.checkers.checkers_piece import Peon, Queen
from shared.types import Side


def empty_checkers_board(side: Side = Side.WHITE, **options) -> CheckersBoard:
    board = CheckersBoard(options or None)
    board._clear()
    board.current_side = side
    return board


def canonical_state(board: CheckersBoard) -> dict:
    state = board.to_dict()
    state["pieces"] = sorted(
        state["pieces"],
        key=lambda p: (str(p["side"]), p["pos"], p["type"]),
    )
    return state


class TestCheckersRules(unittest.TestCase):
    def test_starting_setup_options(self):
        b_default = CheckersBoard()
        self.assertEqual(len(b_default.pieces[Side.WHITE]), 12)
        self.assertEqual(len(b_default.pieces[Side.BLACK]), 12)
        self.assertEqual(len(b_default.get_legal_moves(Side.WHITE)), 7)

        b_two_rows = CheckersBoard({"extra_row": False})
        self.assertEqual(len(b_two_rows.pieces[Side.WHITE]), 8)
        self.assertEqual(len(b_two_rows.pieces[Side.BLACK]), 8)

    def test_mandatory_capture_option(self):
        for mandatory in (True, False):
            board = empty_checkers_board(Side.WHITE, mandatory_capture=mandatory)
            board._place(Peon(5, 2, Side.WHITE))
            board._place(Peon(4, 3, Side.BLACK))
            moves = board.get_legal_moves(Side.WHITE)
            captures = [m for m in moves if m.captures]
            quiets = [m for m in moves if not m.captures]
            self.assertEqual(len(captures), 1)
            if mandatory:
                self.assertEqual(quiets, [])
            else:
                self.assertGreater(len(quiets), 0)

    def test_backward_capture_multijump_and_promotion_stops_chain(self):
        board = empty_checkers_board(Side.WHITE)
        board._place(Peon(4, 3, Side.WHITE))
        board._place(Peon(5, 4, Side.BLACK))
        board._place(Peon(5, 6, Side.BLACK))
        backward_chain = CheckersMove(path=((4, 3), (6, 5), (4, 7)), captures=((5, 4), (5, 6)))
        self.assertIn(backward_chain, board.get_legal_moves(Side.WHITE))

        # Chain stops on promotion row (row 0) and promotes peon to Queen
        promo_board = empty_checkers_board(Side.WHITE)
        promo_board._place(Peon(2, 1, Side.WHITE))
        promo_board._place(Peon(1, 2, Side.BLACK))
        promo_board._place(Peon(1, 4, Side.BLACK))
        promo_move = CheckersMove(path=((2, 1), (0, 3)), captures=((1, 2),))
        moves = promo_board.get_legal_moves(Side.WHITE)
        self.assertIn(promo_move, moves)
        self.assertFalse(any(len(m.captures) > 1 for m in moves))

        before = canonical_state(promo_board)
        undo = promo_board.make_move(promo_move)
        self.assertIsInstance(promo_board.board[0][3], Queen)
        self.assertIsNone(promo_board.board[1][2])
        promo_board.undo_move(undo)
        self.assertEqual(canonical_state(promo_board), before)

    def test_flying_queen_moves_and_captures(self):
        board = empty_checkers_board(Side.WHITE)
        board._place(Queen(7, 0, Side.WHITE))
        board._place(Peon(4, 3, Side.BLACK))
        moves = board.get_legal_moves(Side.WHITE)
        self.assertIn(CheckersMove(path=((7, 0), (5, 2))), moves)
        self.assertIn(CheckersMove(path=((7, 0), (3, 4)), captures=((4, 3),)), moves)

    def test_serialization_and_end_conditions(self):
        board = CheckersBoard({"extra_row": False, "mandatory_capture": True})
        restored = CheckersBoard.from_dict(board.to_dict())
        self.assertEqual(restored.to_dict(), board.to_dict())

        no_pieces = empty_checkers_board(Side.WHITE)
        no_pieces._place(Peon(1, 0, Side.BLACK))
        res1 = no_pieces.get_result()
        self.assertEqual((res1.winner, res1.reason), (Side.BLACK, "no_pieces"))

        blocked = empty_checkers_board(Side.WHITE)
        blocked._place(Peon(3, 0, Side.WHITE))
        blocked._place(Peon(2, 1, Side.BLACK))
        blocked._place(Peon(1, 2, Side.BLACK))
        res2 = blocked.get_result()
        self.assertIsNotNone(res2)
        self.assertEqual((res2.winner, res2.reason), (Side.BLACK, "no_moves"))

    def test_move_order_key(self):
        board = empty_checkers_board(Side.WHITE)
        board._place(Peon(4, 3, Side.WHITE))
        board._place(Peon(1, 0, Side.WHITE))
        board._place(Peon(3, 4, Side.BLACK))

        multi = CheckersMove(path=((4, 3), (2, 5), (0, 3)), captures=((3, 4), (1, 4)))
        single = CheckersMove(path=((4, 3), (2, 5)), captures=((3, 4),))
        promo = CheckersMove(path=((1, 0), (0, 1)))
        quiet = CheckersMove(path=((4, 3), (3, 2)))
        self.assertGreater(board.move_order_key(multi), board.move_order_key(single))
        self.assertGreater(board.move_order_key(single), board.move_order_key(promo))
        self.assertGreater(board.move_order_key(promo), board.move_order_key(quiet))
        self.assertEqual(board.move_order_key(quiet), 0.0)


if __name__ == "__main__":
    unittest.main()
