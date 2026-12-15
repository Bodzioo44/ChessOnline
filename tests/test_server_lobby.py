import unittest

from bots.base import BotConfig
from server.lobby import Lobby
from server.player import Player
from server.server import Server
from shared.protocol import MsgType
from shared.types import GameType, Side


class _DummySock:
    def close(self):
        pass


class TestServerAndLobby(unittest.TestCase):
    def test_lobby_membership_side_selection_and_start_guards(self):
        lobby = Lobby(GameType.CHESS, 1)
        alice = Player("Alice", None)
        bob = Player("Bob", None)
        carl = Player("Carl", None)

        lobby.join(alice)
        self.assertEqual(lobby.host, alice)
        self.assertEqual(alice.side, Side.WHITE)
        self.assertEqual(lobby.get_lobby_info()["sides"], ["white", "black"])

        # Clear side -> None; pick Black; Bob joins -> gets White
        lobby.change_side(alice, "")
        self.assertIsNone(alice.side)
        lobby.change_side(alice, "black")
        self.assertEqual(alice.side, Side.BLACK)

        lobby.join(bob)
        self.assertEqual(bob.side, Side.WHITE)

        # Full lobby rejects 3rd player; non-host cannot kick/add_bot/start
        full_msgs = lobby.join(carl)
        self.assertIn("full", full_msgs[0][2][0].lower())
        _, kicked = lobby.kick(bob, "Alice")
        self.assertIsNone(kicked)
        self.assertIn("Only host", lobby.start(bob)[0][2][0])

        # Cannot take color already held by another participant
        taken_msgs = lobby.change_side(alice, "white")
        self.assertTrue(any("already taken" in m[2][0] for m in taken_msgs if m[1] == MsgType.MESSAGE))

        # Cannot start while any player has no side
        lobby.change_side(alice, "")
        start_blocked = lobby.start(alice)
        self.assertFalse(lobby.live)
        self.assertIn("select a side", start_blocked[0][2][0])

        # Bob moves to Black, Alice takes White -> start honors chosen seats
        lobby.change_side(bob, "black")
        lobby.change_side(alice, "white")
        lobby.start(alice)
        self.assertTrue(lobby.live)
        self.assertEqual(lobby.session.seats[Side.WHITE], alice)
        self.assertEqual(lobby.session.seats[Side.BLACK], bob)

        # Mid-game leave and side change are blocked
        _, remove_flag = lobby.leave(alice)
        self.assertFalse(remove_flag)
        self.assertIn("Cannot leave", lobby.leave(alice)[0][0][2][0])
        self.assertIn("after game started", lobby.change_side(alice, "black")[0][2][0])

    def test_game_session_validation_resign_and_reconnect(self):
        lobby = Lobby(GameType.CHESS, 1)
        alice = Player("Alice", None)
        bob = Player("Bob", None)
        lobby.join(alice)
        lobby.join(bob)
        lobby.start(alice)

        # Wrong turn / stale ply / illegal move rejected
        wrong_turn = lobby.make_move(bob, {"move": {"start": [1, 4], "end": [3, 4]}, "ply": 0})
        self.assertEqual(wrong_turn[0][1], MsgType.MOVE_REJECTED)

        stale = lobby.make_move(alice, {"move": {"start": [6, 4], "end": [4, 4]}, "ply": 99})
        self.assertEqual([m[1] for m in stale], [MsgType.MOVE_REJECTED, MsgType.GAME_STATE])

        # Human cannot spoof simulated_moves
        ok_msgs = lobby.make_move(alice, {"move": {"start": [6, 4], "end": [4, 4]}, "ply": 0, "simulated_moves": 777})
        upd = [m[2] for m in ok_msgs if m[1] == MsgType.GAME_UPDATE][0]
        self.assertIsNone(upd["simulated_moves"])

        # Live disconnect keeps seat for reconnect
        _, add_disc, remove_lobby = lobby.disconnect_player(bob)
        self.assertTrue(add_disc)
        self.assertFalse(remove_lobby)
        rec_msgs = lobby.reconnect_player(bob)
        snap = [m[2] for m in rec_msgs if m[1] == MsgType.GAME_STATE][0]
        self.assertEqual(snap["ply"], 1)
        self.assertEqual(snap["my_side"], "black")

        # Resign ends game and allows post-game leave + host transfer
        resign_msgs = lobby.resign(alice)
        self.assertEqual(lobby.session.result.winner, Side.BLACK)
        self.assertTrue(any(m[1] == MsgType.GAME_OVER for m in resign_msgs))

        lobby.leave(alice)
        self.assertEqual(lobby.host, bob)
        _, should_remove = lobby.leave(bob)
        self.assertTrue(should_remove)

    def test_bot_simulated_moves_and_server_auto_broadcast(self):
        srv = Server("127.0.0.1", 0)
        srv.sock.close()
        self.addCleanup(srv.bot_worker.shutdown)

        sent = []
        srv.send = lambda conn, mt, data=None: sent.append((conn, mt, data))

        s_host = _DummySock()
        s_idle = _DummySock()
        srv.players[s_host] = Player("Host", s_host)
        srv.players[s_idle] = Player("Idle", s_idle)

        # Create -> auto-broadcasts to idle browser only
        srv.handle_message({"type": MsgType.CREATE_LOBBY, "data": {"game": "chess"}}, s_host)
        pushes = [d for conn, mt, d in sent if conn is s_idle and mt == MsgType.REQUEST_LOBBIES]
        self.assertEqual(len(pushes), 1)
        self.assertEqual(pushes[0][0]["game_name"], "Chess")
        self.assertFalse(any(conn is s_host and mt == MsgType.REQUEST_LOBBIES for conn, mt, _ in sent))

        # Add bot -> auto-broadcasts updated player count; simulate bot move recording
        sent.clear()
        srv.handle_message({"type": MsgType.ADD_BOT, "data": BotConfig("alphabeta", depth=2).to_dict()}, s_host)
        pushes = [d for conn, mt, d in sent if conn is s_idle and mt == MsgType.REQUEST_LOBBIES]
        self.assertEqual(len(pushes), 1)
        self.assertEqual(len(pushes[0][0]["players"]), 2)

        lobby = srv.lobbies[1]
        bot = [p for p in lobby.players if p.is_bot][0]
        lobby.start(srv.players[s_host])
        lobby.make_move(srv.players[s_host], {"move": {"start": [6, 4], "end": [4, 4]}, "ply": 0})
        bot_msgs = lobby.make_move(bot, {"move": {"start": [1, 4], "end": [3, 4]}, "ply": 1, "simulated_moves": 321})
        bot_upd = [m[2] for m in bot_msgs if m[1] == MsgType.GAME_UPDATE][0]
        self.assertEqual(bot_upd["simulated_moves"], 321)
        self.assertEqual(lobby.session.snapshot()["bot_simulated_moves"], {"black": 321})

        # Invalid join does not trigger broadcast
        sent.clear()
        srv.handle_message({"type": MsgType.JOIN_LOBBY, "data": 999}, s_idle)
        self.assertFalse(any(mt == MsgType.REQUEST_LOBBIES for _, mt, _ in sent))


if __name__ == "__main__":
    unittest.main()
