import os
from pathlib import Path
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtCore import QRectF
from PyQt6.QtWidgets import QApplication

from client.controller import GameController
from client.renderers.base import BoardRenderer
from client.renderers.chess_renderer import ChessRenderer, PIECE_FILES
from games.checkers import CheckersBoard
from games.chess import ChessBoard
from games.chess.chess_move import ChessMove
from shared.types import Side

_APP = QApplication.instance() or QApplication([])
ROOT = Path(__file__).resolve().parents[1]


class TestClientLogicAndAssets(unittest.TestCase):
    def test_controller_selection_locking_resync_and_bot_stats(self):
        ctrl = GameController()
        chess_board = ChessBoard()
        ctrl.load_state(
            {
                "game_type": "chess",
                "options": chess_board.options,
                "my_side": "white",
                "players": {"white": "Alice", "black": "Bot#1"},
                "bots": ["black"],
                "bot_simulated_moves": {"black": 500},
                "board": chess_board.to_dict(),
                "ply": 0,
                "last_move": None,
                "result": None,
            }
        )
        self.assertTrue(ctrl.is_my_turn())
        self.assertEqual(ctrl.last_bot_simulated_moves[Side.BLACK], 500)

        # Clicking empty square does nothing; clicking own pawn selects & highlights legal targets
        self.assertIsNone(ctrl.handle_square_click((4, 4)))
        self.assertEqual(ctrl.selected_path, [])
        self.assertIsNone(ctrl.handle_square_click((6, 4)))
        self.assertEqual(ctrl.selected_path, [(6, 4)])
        self.assertEqual(set(ctrl.highlighted_squares()), {(5, 4), (4, 4)})

        # Clicking target submits move and locks input until update/rejection
        payload = ctrl.handle_square_click((4, 4))
        self.assertEqual(payload, {"move": {"start": [6, 4], "end": [4, 4]}, "ply": 0})
        self.assertFalse(ctrl.is_my_turn())

        # Rejection unlocks input
        ctrl.on_move_rejected({"reason": "Test error"})
        self.assertTrue(ctrl.is_my_turn())
        self.assertEqual(ctrl.last_error, "Test error")

        # Out-of-order ply triggers resync (False); valid ply updates board & stats
        self.assertFalse(ctrl.apply_update({"ply": 5, "move": {"start": [6, 4], "end": [4, 4]}}))
        self.assertTrue(
            ctrl.apply_update(
                {
                    "ply": 1,
                    "move": {"start": [6, 4], "end": [4, 4]},
                    "side": "white",
                    "simulated_moves": None,
                    "result": None,
                }
            )
        )
        self.assertEqual(ctrl.last_move_path, ((6, 4), (4, 4)))
        self.assertTrue(
            ctrl.apply_update(
                {
                    "ply": 2,
                    "move": {"start": [1, 4], "end": [3, 4]},
                    "side": "black",
                    "simulated_moves": 1234,
                    "result": None,
                }
            )
        )
        self.assertEqual(ctrl.last_bot_simulated_moves[Side.BLACK], 1234)

    def test_controller_checkers_multijump_and_promotion_callback(self):
        # Checkers step-by-step multi-jump path
        chk = CheckersBoard()
        chk._clear()
        from games.checkers.checkers_piece import Peon

        chk._place(Peon(4, 3, Side.WHITE))
        chk._place(Peon(3, 4, Side.BLACK))
        chk._place(Peon(1, 4, Side.BLACK))

        ctrl = GameController()
        ctrl.load_state(
            {
                "game_type": "checkers",
                "options": chk.options,
                "my_side": "white",
                "players": {"white": "A", "black": "B"},
                "board": chk.to_dict(),
                "ply": 0,
                "result": None,
            }
        )
        self.assertIsNone(ctrl.handle_square_click((4, 3)))
        self.assertIsNone(ctrl.handle_square_click((2, 5)))  # intermediate jump square
        self.assertEqual(ctrl.selected_path, [(4, 3), (2, 5)])
        payload = ctrl.handle_square_click((0, 3))
        self.assertEqual(
            payload,
            {"move": {"path": [[4, 3], [2, 5], [0, 3]], "captures": [[3, 4], [1, 4]]}, "ply": 0},
        )

        # Chess promotion chooser callback (selecting Queen)
        cb_board = ChessBoard()
        cb_board._clear()
        from games.chess.chess_piece import King, Pawn

        cb_board._place(King(7, 4, Side.WHITE, first_move=False))
        cb_board._place(King(0, 4, Side.BLACK, first_move=False))
        cb_board._place(Pawn(1, 0, Side.WHITE, first_move=False))

        ctrl.load_state(
            {
                "game_type": "chess",
                "options": {},
                "my_side": "white",
                "players": {"white": "A", "black": "B"},
                "board": cb_board.to_dict(),
                "ply": 0,
                "result": None,
            }
        )
        ctrl.handle_square_click((1, 0))
        promo_payload = ctrl.handle_square_click(
            (0, 0),
            choose_option_cb=lambda opts: next(o for o in opts if o == ChessMove((1, 0), (0, 0), "N")),
        )
        self.assertEqual(promo_payload["move"]["promotion"], "N")

    def test_board_renderer_perspective_and_square_at(self):
        for perspective in (Side.WHITE, Side.BLACK):
            for r in range(8):
                for c in range(8):
                    vr, vc = BoardRenderer.board_to_view(r, c, 8, perspective)
                    self.assertEqual(BoardRenderer.view_to_board(vr, vc, 8, perspective), (r, c))

        renderer = ChessRenderer()
        rect = QRectF(0, 0, 400, 400)
        self.assertEqual(renderer.square_at(10, 10, rect, 8, Side.WHITE), (0, 0))
        self.assertEqual(renderer.square_at(10, 10, rect, 8, Side.BLACK), (7, 7))
        self.assertIsNone(renderer.square_at(-5, 10, rect, 8, Side.WHITE))

    def test_svg_assets_lowercase_and_valid(self):
        # Verify exact filesystem casing so Linux case-sensitive FS works too
        self.assertIn("assets", os.listdir(ROOT))
        self.assertIn("svg", os.listdir(ROOT / "assets"))
        svg_files = set(os.listdir(ROOT / "assets" / "svg"))
        self.assertTrue(set(PIECE_FILES.values()).issubset(svg_files))

        renderer = ChessRenderer()
        for side, symbol in PIECE_FILES:
            svg = renderer._get_renderer(side, symbol)
            self.assertIsNotNone(svg)
            self.assertTrue(svg.isValid())
            pm = renderer.get_piece_pixmap(side, symbol)
            self.assertFalse(pm.isNull())
            self.assertEqual((pm.width(), pm.height()), (96, 96))


if __name__ == "__main__":
    unittest.main()
