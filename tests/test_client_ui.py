import os
import tempfile
from time import monotonic
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtCore import QSettings, Qt, QTimer
from PyQt6.QtGui import QPixmap
from PyQt6.QtWidgets import QApplication, QComboBox, QMessageBox, QSplitter, QToolButton

from client.add_bot_dialog import AddBotDialog
from client.main_window import MainWindow
from games.chess import ChessBoard
from games.chess.chess_move import ChessMove
from shared.protocol import MsgType

_APP = QApplication.instance() or QApplication([])


class TestClientUI(unittest.TestCase):
    def setUp(self):
        self._tmpdir = tempfile.TemporaryDirectory()
        self.ini_path = os.path.join(self._tmpdir.name, "client.ini")
        self.settings = QSettings(self.ini_path, QSettings.Format.IniFormat)
        self.win = MainWindow(settings=self.settings)

    def tearDown(self):
        self.win.close()
        self._tmpdir.cleanup()

    def test_add_bot_dialog_defaults_and_toggles(self):
        dlg = AddBotDialog()
        default_cfg = dlg.bot_config()
        self.assertEqual(default_cfg.algorithm, "alphabeta")
        self.assertEqual(default_cfg.depth, 5)
        self.assertTrue(default_cfg.move_ordering)
        self.assertTrue(default_cfg.move_cache)
        self.assertTrue(default_cfg.randomize_moves)
        self.assertTrue(dlg.seed_input.isEnabled())

        dlg.seed_input.setText("99")
        dlg.move_ordering_check.setChecked(False)
        dlg.move_cache_check.setChecked(False)
        dlg.randomize_moves_check.setChecked(False)
        self.assertFalse(dlg.seed_input.isEnabled())
        self.assertFalse(dlg.seed_label.isEnabled())

        custom = dlg.bot_config()
        self.assertFalse(custom.move_ordering)
        self.assertFalse(custom.move_cache)
        self.assertFalse(custom.randomize_moves)
        self.assertIsNone(custom.seed)

    def test_connection_splitter_and_qsettings_persistence(self):
        self.assertLessEqual(self.win.connection_card.maximumWidth(), 400)
        self.assertTrue(self.win.conn_error_label.wordWrap())
        self.assertIsInstance(self.win.main_splitter, QSplitter)
        self.assertFalse(self.win.main_splitter.childrenCollapsible())
        self.assertFalse(hasattr(self.win, "game_status_label"))
        self.assertFalse(self.win.board_widget.hasMouseTracking())

        self.win.ip_input.setText("10.0.0.5")
        self.win.port_input.setValue(5555)
        self.win.name_input.setText("Alice")

        calls = []
        with patch.object(self.win.network, "connect_to_server", side_effect=lambda *a: calls.append(a)):
            self.win.ip_input.returnPressed.emit()
        self.assertEqual(calls, [("Alice", "10.0.0.5", 5555)])

        self.win.show()
        _APP.processEvents()
        self.win.resize(760, 700)
        self.win.main_splitter.setSizes([500, 240])
        _APP.processEvents()
        saved_sizes = self.win.main_splitter.sizes()
        self.win._save_settings()
        self.win.close()

        reopened = MainWindow(settings=QSettings(self.ini_path, QSettings.Format.IniFormat))
        try:
            reopened.show()
            _APP.processEvents()
            self.assertEqual(reopened.ip_input.text(), "10.0.0.5")
            self.assertEqual(reopened.port_input.value(), 5555)
            self.assertEqual(reopened.name_input.text(), "Alice")
            self.assertEqual((reopened.size().width(), reopened.size().height()), (760, 700))
            self.assertEqual(reopened.main_splitter.sizes(), saved_sizes)
        finally:
            reopened.close()

    def test_lobby_list_side_selector_and_status_bar(self):
        win = self.win
        sent = []
        win.network.send = lambda mt, data=None: sent.append((mt, data))

        self.assertIn("Disconnected", win.status_conn_label.text())
        self.assertFalse(win.message_input.isEnabled())
        lobby_tab_idx = win.chat_tabs.indexOf(win.lobby_chat_tab)
        self.assertFalse(win.chat_tabs.isTabVisible(lobby_tab_idx))

        win.network.ip = "127.0.0.1"
        win.network.port = 4444
        win.network.name = "Alice"
        win.network.running = True
        win.network.last_comm_time = monotonic() - 75
        win.network.connected.emit()

        self.assertTrue(win.message_input.isEnabled())
        self.assertIn("127.0.0.1:4444", win.status_conn_label.text())
        self.assertIn("Alice", win.status_conn_label.text())
        self.assertIn("1m 15s ago", win.status_comm_label.text())

        win.network._handle_message({"type": MsgType.MESSAGE, "data": ["hi"]})
        self.assertIn("0s ago", win.status_comm_label.text())

        # Lobby list formatting + join button guards + selection preservation
        win.network.lobbies_received.emit(
            [
                {"id": 1, "players": ["Bob"], "size": 2, "game_type": "chess", "game_name": "Chess", "live": False},
                {"id": 2, "players": ["C", "D"], "size": 2, "game_type": "checkers", "game_name": "Checkers", "live": False},
            ]
        )
        r0 = win.lobby_list_tree.topLevelItem(0)
        r1 = win.lobby_list_tree.topLevelItem(1)
        self.assertEqual([r0.text(i) for i in range(5)], ["#1", "Chess", "1/2", "Bob", "Waiting"])
        self.assertEqual([r1.text(i) for i in range(5)], ["#2", "Checkers", "2/2", "C, D", "Full"])

        win.lobby_list_tree.setCurrentItem(r1)
        self.assertFalse(win.join_lobby_btn.isEnabled())
        win.lobby_list_tree.setCurrentItem(r0)
        self.assertTrue(win.join_lobby_btn.isEnabled())

        # Side selection dropdown only on Alice's row + equal dot icon sizes
        w_img = win._side_icon("white").pixmap(14, 14).toImage()
        b_img = win._side_icon("black").pixmap(14, 14).toImage()
        bbox = lambda img: (
            min(x for y in range(14) for x in range(14) if img.pixelColor(x, y).alpha() > 0),
            min(y for y in range(14) for x in range(14) if img.pixelColor(x, y).alpha() > 0),
            max(x for y in range(14) for x in range(14) if img.pixelColor(x, y).alpha() > 0),
            max(y for y in range(14) for x in range(14) if img.pixelColor(x, y).alpha() > 0),
        )
        self.assertEqual(bbox(w_img), bbox(b_img))

        win.network.lobby_joined.emit(
            {
                "id": 1,
                "game_type": "chess",
                "size": 2,
                "host": "Alice",
                "sides": ["white", "black"],
                "players": [["Alice", "white"], ["Bob", "black"]],
            }
        )
        self.assertTrue(win.chat_tabs.isTabVisible(lobby_tab_idx))
        it0 = win.lobby_players_tree.topLevelItem(0)
        it1 = win.lobby_players_tree.topLevelItem(1)
        cb0 = win.lobby_players_tree.itemWidget(it0, 1)
        self.assertIsInstance(cb0, QComboBox)
        self.assertIsNone(win.lobby_players_tree.itemWidget(it1, 1))
        self.assertEqual(it1.text(1), "Black")
        self.assertFalse(cb0.model().item(cb0.findData("black")).isEnabled())
        self.assertTrue(win.start_lobby_btn.isEnabled())

        none_idx = cb0.findData("")
        cb0.setCurrentIndex(none_idx)
        cb0.activated.emit(none_idx)
        self.assertIn((MsgType.CHANGE_SIDE, {"side": ""}), sent)

        win.network.lobby_updated.emit({"host": "Alice", "players": [["Alice", ""], ["Bob", "black"]]})
        self.assertFalse(win.start_lobby_btn.isEnabled())

    def test_game_player_bars_chat_badges_resign_and_promotion_dialog(self):
        win = self.win
        sent = []
        win.network.send = lambda mt, data=None: sent.append((mt, data))
        win.network.name = "Alice"
        win.network.running = True
        win.network.connected.emit()

        snap = {
            "game_type": "chess",
            "options": {},
            "my_side": "white",
            "players": {"white": "Alice", "black": "Bot#1"},
            "bots": ["black"],
            "bot_simulated_moves": {},
            "board": ChessBoard().to_dict(),
            "ply": 0,
            "last_move": None,
            "result": None,
        }
        win.network.game_state_received.emit(snap)
        self.assertIn("Your turn", win.bottom_player_turn.text())
        self.assertTrue(win.resign_btn.isEnabled())
        self.assertFalse(win.back_to_lobbies_btn.isEnabled())

        # Unread chat badge on inactive Global Chat tab + HTML escaping
        win.network.global_chat_received.emit(["Eve: <b>hi</b>"])
        g_idx = win.chat_tabs.indexOf(win.global_chat_tab)
        self.assertEqual(win.chat_tabs.tabText(g_idx), "Global Chat (1)")
        self.assertIn("&lt;b&gt;hi&lt;/b&gt;", win.global_chat_text.toHtml())

        # Moves update bot simulated count & board render
        win.network.game_update_received.emit({"ply": 1, "move": {"start": [6, 4], "end": [4, 4]}, "side": "white", "simulated_moves": None, "result": None})
        win.network.game_update_received.emit({"ply": 2, "move": {"start": [1, 4], "end": [3, 4]}, "side": "black", "simulated_moves": 1420, "result": None})
        self.assertIn("Simulated: <b>1,420</b> moves", win.top_player_turn.text())

        win.board_widget.resize(320, 320)
        pix = QPixmap(320, 320)
        win.board_widget.render(pix)
        self.assertFalse(pix.isNull())

        # Promotion icon picker
        promo_opts = [
            ChessMove((1, 0), (0, 0), "Q"),
            ChessMove((1, 0), (0, 0), "R"),
            ChessMove((1, 0), (0, 0), "B"),
            ChessMove((1, 0), (0, 0), "N"),
        ]
        QTimer.singleShot(0, lambda: _APP.activeModalWidget().findChildren(QToolButton)[0].click())
        chosen = win.board_widget._choose_option(promo_opts)
        self.assertEqual(chosen, promo_opts[0])

        # Resign confirmation dialog
        with patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.No):
            win.resign_btn.click()
        self.assertNotIn((MsgType.RESIGN, None), sent)

        with patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.Yes):
            win.resign_btn.click()
        self.assertIn((MsgType.RESIGN, None), sent)

        win.network.game_over.emit({"winner": "black", "reason": "resignation"})
        self.assertFalse(win.resign_btn.isEnabled())
        self.assertTrue(win.back_to_lobbies_btn.isEnabled())
        win.board_widget.render(pix)


if __name__ == "__main__":
    unittest.main()
