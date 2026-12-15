from pathlib import Path
import socket

from PyQt6 import uic
from PyQt6.QtCore import QSettings
from PyQt6.QtWidgets import (
    QDialog,
    QMainWindow,
    QPushButton,
    QTextEdit,
    QTreeWidgetItem,
)

from client.add_bot_dialog import AddBotDialog
from client.network import NetworkClient
from games.registry import list_games
from shared.protocol import MsgType, get_local_ip

UI_PATH = Path(__file__).resolve().parent / "ui" / "main_window.ui"


class MainWindow(QMainWindow):
    def __init__(self, parent=None, settings: QSettings | None = None):
        super().__init__(parent)
        uic.loadUi(str(UI_PATH), self)

        self.settings = settings if settings is not None else QSettings("ChessOnline", "Client")
        self.network = NetworkClient(self)
        self._load_settings()
        self._populate_game_buttons()
        self._connect_signals()
        self.stacked.setCurrentWidget(self.connection_page)

    def _load_settings(self):
        ip = str(self.settings.value("connection/ip", get_local_ip()) or get_local_ip())
        port = int(self.settings.value("connection/port", 4444, type=int))
        name = str(self.settings.value("connection/name", "Player") or "Player")
        self.ip_input.setText(ip)
        self.port_input.setValue(port if 1 <= port <= 65535 else 4444)
        self.name_input.setText(name)

    def _save_settings(self):
        ip = self.ip_input.text().strip()
        name = self.name_input.text().strip()
        if ip:
            self.settings.setValue("connection/ip", ip)
        if name:
            self.settings.setValue("connection/name", name)
        self.settings.setValue("connection/port", self.port_input.value())
        self.settings.sync()

    def _populate_game_buttons(self):
        for game_def in list_games():
            btn = QPushButton(f"{game_def.display_name} ({game_def.player_count} Players)", self.lobby_create_page)
            btn.clicked.connect(
                lambda _checked=False, gt=game_def.game_type: self.network.send(
                    MsgType.CREATE_LOBBY, {"game": str(gt)}
                )
            )
            self.lobby_create_games_layout.addWidget(btn)

    def _connect_signals(self):
        # UI -> NetworkClient
        self.connect_button.clicked.connect(self._on_connect_clicked)
        self.create_lobby_btn.clicked.connect(lambda: self.stacked.setCurrentWidget(self.lobby_create_page))
        self.join_lobby_btn.clicked.connect(self._on_join_clicked)
        self.refresh_lobbies_btn.clicked.connect(lambda: self.network.send(MsgType.REQUEST_LOBBIES))
        self.cancel_create_btn.clicked.connect(lambda: self.stacked.setCurrentWidget(self.lobby_list_page))
        self.leave_lobby_btn.clicked.connect(lambda: self.network.send(MsgType.LEAVE_LOBBY))
        self.start_lobby_btn.clicked.connect(lambda: self.network.send(MsgType.START_LOBBY))
        self.kick_player_btn.clicked.connect(self._on_kick_clicked)
        self.add_bot_btn.clicked.connect(self._on_add_bot_clicked)
        self.resign_btn.clicked.connect(lambda: self.network.send(MsgType.RESIGN))
        self.back_to_lobbies_btn.clicked.connect(lambda: self.network.send(MsgType.LEAVE_LOBBY))
        self.message_input.returnPressed.connect(self._on_chat_submit)

        self.board_widget.move_submitted.connect(lambda payload: self.network.send(MsgType.MAKE_MOVE, payload))
        self.board_widget.status_changed.connect(self.game_status_label.setText)

        # NetworkClient -> UI
        self.network.connected.connect(lambda: self.stacked.setCurrentWidget(self.lobby_list_page))
        self.network.disconnected.connect(self._on_disconnected)
        self.network.lobbies_received.connect(self._set_lobby_list)
        self.network.lobby_joined.connect(self._on_lobby_joined)
        self.network.lobby_updated.connect(self._set_lobby_players)
        self.network.lobby_left.connect(self._on_lobby_left)
        self.network.game_state_received.connect(self._on_game_state)
        self.network.game_update_received.connect(self._on_game_update)
        self.network.move_rejected.connect(self._on_move_rejected)
        self.network.game_over.connect(self.board_widget.on_game_over)
        self.network.message_received.connect(self._on_server_messages)
        self.network.global_chat_received.connect(lambda lines: self._append_chat(self.global_chat_text, lines))
        self.network.lobby_chat_received.connect(lambda lines: self._append_chat(self.lobby_chat_text, lines))

    # ------------------------------------------------------------------ UI handlers
    def _on_connect_clicked(self):
        name = self.name_input.text().strip()
        ip = self.ip_input.text().strip()
        port = self.port_input.value()
        if not name or not ip:
            self.conn_error_label.setText("Enter server IP and player name.")
            return
        self._save_settings()
        try:
            self.conn_error_label.setText("")
            self.network.connect_to_server(name, ip, port)
        except socket.error as error:
            self.conn_error_label.setText(f"Connection failed: {error}")

    def _on_join_clicked(self):
        if selected := self.lobby_list_tree.selectedItems():
            self.network.send(MsgType.JOIN_LOBBY, selected[0].text(0))

    def _on_kick_clicked(self):
        if selected := self.lobby_players_tree.selectedItems():
            self.network.send(MsgType.KICK_PLAYER, selected[0].text(0))

    def _on_add_bot_clicked(self):
        dialog = AddBotDialog(self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            try:
                config = dialog.bot_config()
            except ValueError as error:
                self._on_server_messages([f"Invalid bot settings: {error}"])
                return
            self.network.send(MsgType.ADD_BOT, config.to_dict())

    def _on_chat_submit(self):
        text = self.message_input.text().strip()
        if not text or not self.network.running:
            return
        msg_type = MsgType.LOBBY_CHAT if self.chat_tabs.currentWidget() == self.lobby_chat_tab else MsgType.GLOBAL_CHAT
        self.network.send(msg_type, [f"{self.network.name}: {text}"])
        self.message_input.clear()

    # ------------------------------------------------------------------ Network slots
    def _on_disconnected(self, reason: str):
        if reason:
            self.conn_error_label.setText(reason)
        self.stacked.setCurrentWidget(self.connection_page)

    def _on_lobby_joined(self, info: dict):
        self.lobby_id_label.setText(f"Lobby ID: {info.get('id', '')}")
        self.lobby_type_label.setText(f"Game: {info.get('game_type', '')}")
        self.lobby_size_label.setText(f"Size: {info.get('size', '')}")
        self._set_lobby_players(info.get("players", []))
        self.stacked.setCurrentWidget(self.lobby_info_page)

    def _on_lobby_left(self, lobbies: list):
        self._set_lobby_list(lobbies)
        self.stacked.setCurrentWidget(self.lobby_list_page)

    def _on_game_state(self, state: dict):
        self.board_widget.load_state(state)
        self.stacked.setCurrentWidget(self.game_page)

    def _on_game_update(self, update: dict):
        if not self.board_widget.apply_update(update):
            self.network.send(MsgType.GAME_STATE)

    def _on_move_rejected(self, data: dict):
        self.board_widget.on_move_rejected(data)
        self._on_server_messages([data.get("reason", "Move rejected.")])

    def _on_server_messages(self, lines: list[str]):
        formatted = [f"[Server] {line}" for line in lines]
        target = self.lobby_chat_text if self.network.current_lobby_type else self.global_chat_text
        self._append_chat(target, formatted)

    @staticmethod
    def _append_chat(widget: QTextEdit, lines: list[str]):
        for line in lines:
            widget.append(line)
        bar = widget.verticalScrollBar()
        bar.setValue(bar.maximum())

    def _set_lobby_list(self, lobbies: list):
        self.lobby_list_tree.clear()
        for row in lobbies:
            item = QTreeWidgetItem([str(v) for v in row])
            self.lobby_list_tree.addTopLevelItem(item)

    def _set_lobby_players(self, players: list):
        self.lobby_players_tree.clear()
        for row in players:
            item = QTreeWidgetItem([str(v) for v in row])
            self.lobby_players_tree.addTopLevelItem(item)

    def closeEvent(self, event):
        self._save_settings()
        if self.network.running:
            self.network.disconnect_from_server()
        event.accept()
