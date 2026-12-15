import html
from pathlib import Path
import socket
from time import monotonic, strftime

from PyQt6 import uic
from PyQt6.QtCore import QByteArray, QRectF, QSettings, Qt, QTimer
from PyQt6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap
from PyQt6.QtWidgets import (
    QComboBox,
    QDialog,
    QHeaderView,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QTextEdit,
    QTreeWidgetItem,
)

from client.add_bot_dialog import AddBotDialog
from client.network import NetworkClient
from games.registry import list_games
from shared.protocol import MsgType, get_local_ip
from shared.types import Side

UI_PATH = Path(__file__).resolve().parent / "ui" / "main_window.ui"


class MainWindow(QMainWindow):
    def __init__(self, parent=None, settings: QSettings | None = None):
        super().__init__(parent)
        uic.loadUi(str(UI_PATH), self)

        self.settings = settings if settings is not None else QSettings("ChessOnline", "Client")
        self.network = NetworkClient(self)
        self._in_lobby: bool = False
        self._lobby_host: str | None = None
        self._lobby_size: int = 0
        self._lobby_sides: list[str] = ["white", "black"]
        self._unread_counts: dict = {
            self.global_chat_tab: 0,
            self.lobby_chat_tab: 0,
        }

        self.status_conn_label = QLabel(self)
        self.status_comm_label = QLabel(self)
        self.statusbar.addWidget(self.status_conn_label, 1)
        self.statusbar.addPermanentWidget(self.status_comm_label)
        self._status_timer = QTimer(self)
        self._status_timer.setInterval(1000)
        self._status_timer.timeout.connect(self._update_status_bar)

        self.main_splitter.setStretchFactor(0, 3)
        self.main_splitter.setStretchFactor(1, 1)

        lobby_header = self.lobby_list_tree.header()
        for col in (0, 1, 2, 4):
            lobby_header.setSectionResizeMode(col, QHeaderView.ResizeMode.ResizeToContents)
        lobby_header.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)

        players_header = self.lobby_players_tree.header()
        players_header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        players_header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)

        self._load_settings()
        self._populate_game_buttons()
        self._connect_signals()
        self._set_chat_connected(False)
        self._set_in_lobby(False)
        self._update_lobby_list_buttons()
        self._update_lobby_info_buttons()
        self._update_game_buttons()
        self._update_player_bars()
        self._update_status_bar()
        self.stacked.setCurrentWidget(self.connection_page)

    def _load_settings(self):
        ip = str(self.settings.value("connection/ip", get_local_ip()) or get_local_ip())
        port = int(self.settings.value("connection/port", 4444, type=int))
        name = str(self.settings.value("connection/name", "Player") or "Player")
        self.ip_input.setText(ip)
        self.port_input.setValue(port if 1 <= port <= 65535 else 4444)
        self.name_input.setText(name)

        if self.settings.contains("window/geometry"):
            geometry = self.settings.value("window/geometry", type=QByteArray)
            if isinstance(geometry, QByteArray) and not geometry.isEmpty():
                self.restoreGeometry(geometry)

        if self.settings.contains("window/splitter"):
            splitter_state = self.settings.value("window/splitter", type=QByteArray)
            if isinstance(splitter_state, QByteArray) and not splitter_state.isEmpty():
                self.main_splitter.restoreState(splitter_state)
        else:
            self.main_splitter.setSizes([640, 220])

    def _save_settings(self):
        ip = self.ip_input.text().strip()
        name = self.name_input.text().strip()
        if ip:
            self.settings.setValue("connection/ip", ip)
        if name:
            self.settings.setValue("connection/name", name)
        self.settings.setValue("connection/port", self.port_input.value())
        self.settings.setValue("window/geometry", self.saveGeometry())
        self.settings.setValue("window/splitter", self.main_splitter.saveState())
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
        self.ip_input.returnPressed.connect(self._on_connect_clicked)
        self.name_input.returnPressed.connect(self._on_connect_clicked)
        if self.port_input.lineEdit() is not None:
            self.port_input.lineEdit().returnPressed.connect(self._on_connect_clicked)

        self.create_lobby_btn.clicked.connect(lambda: self.stacked.setCurrentWidget(self.lobby_create_page))
        self.join_lobby_btn.clicked.connect(self._on_join_clicked)
        self.lobby_list_tree.itemSelectionChanged.connect(self._update_lobby_list_buttons)
        self.lobby_list_tree.itemDoubleClicked.connect(lambda _item, _col: self._on_join_clicked())
        self.disconnect_btn.clicked.connect(self._on_disconnect_clicked)

        self.cancel_create_btn.clicked.connect(lambda: self.stacked.setCurrentWidget(self.lobby_list_page))
        self.leave_lobby_btn.clicked.connect(lambda: self.network.send(MsgType.LEAVE_LOBBY))
        self.start_lobby_btn.clicked.connect(lambda: self.network.send(MsgType.START_LOBBY))
        self.kick_player_btn.clicked.connect(self._on_kick_clicked)
        self.lobby_players_tree.itemSelectionChanged.connect(self._update_lobby_info_buttons)
        self.add_bot_btn.clicked.connect(self._on_add_bot_clicked)

        self.resign_btn.clicked.connect(self._on_resign_clicked)
        self.back_to_lobbies_btn.clicked.connect(lambda: self.network.send(MsgType.LEAVE_LOBBY))
        self.message_input.returnPressed.connect(self._on_chat_submit)
        self.chat_tabs.currentChanged.connect(self._on_chat_tab_changed)

        self.board_widget.move_submitted.connect(self._on_move_submitted)

        # NetworkClient -> UI
        self.network.connected.connect(self._on_connected)
        self.network.disconnected.connect(self._on_disconnected)
        self.network.server_activity.connect(self._update_status_bar)
        self.network.lobbies_received.connect(self._set_lobby_list)
        self.network.lobby_joined.connect(self._on_lobby_joined)
        self.network.lobby_updated.connect(self._on_lobby_updated)
        self.network.lobby_left.connect(self._on_lobby_left)
        self.network.game_state_received.connect(self._on_game_state)
        self.network.game_update_received.connect(self._on_game_update)
        self.network.move_rejected.connect(self._on_move_rejected)
        self.network.game_over.connect(self._on_game_over)
        self.network.message_received.connect(self._on_server_messages)
        self.network.global_chat_received.connect(lambda lines: self._append_chat(self.global_chat_text, lines))
        self.network.lobby_chat_received.connect(lambda lines: self._append_chat(self.lobby_chat_text, lines))

    # ------------------------------------------------------------------ UI handlers
    def _on_connect_clicked(self):
        name = self.name_input.text().strip()
        ip = self.ip_input.text().strip()
        port = self.port_input.value()
        if not name or not ip:
            self._set_conn_error("Enter server IP and player name.")
            return
        self._save_settings()
        try:
            self._set_conn_error("")
            self.network.connect_to_server(name, ip, port)
        except socket.error as error:
            self._set_conn_error(f"Connection failed: {error}")

    def _set_conn_error(self, text: str):
        self.conn_error_label.setText(f"<font color='red'>{html.escape(text)}</font>" if text else "")

    def _on_disconnect_clicked(self):
        self.network.disconnect_from_server()

    def _on_join_clicked(self):
        if selected := self.lobby_list_tree.selectedItems():
            item = selected[0]
            can_join = item.data(0, Qt.ItemDataRole.UserRole + 1)
            if can_join is False:
                return
            lobby_id = item.data(0, Qt.ItemDataRole.UserRole) or item.text(0)
            self.network.send(MsgType.JOIN_LOBBY, lobby_id)

    def _on_side_changed(self, combo: QComboBox):
        side_name = combo.currentData()
        if side_name is not None:
            self.network.send(MsgType.CHANGE_SIDE, {"side": side_name})

    def _on_kick_clicked(self):
        if selected := self.lobby_players_tree.selectedItems():
            target = selected[0].data(0, Qt.ItemDataRole.UserRole) or selected[0].text(0)
            if target and target != self.network.name:
                self.network.send(MsgType.KICK_PLAYER, target)

    def _on_resign_clicked(self):
        if self.board_widget.controller.result is not None:
            return
        reply = QMessageBox.question(
            self,
            "Resign",
            "Are you sure you want to resign?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply == QMessageBox.StandardButton.Yes:
            self.network.send(MsgType.RESIGN)

    def _on_add_bot_clicked(self):
        dialog = AddBotDialog(self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            try:
                config = dialog.bot_config()
            except ValueError as error:
                self._on_server_messages([f"Invalid bot settings: {error}"])
                return
            self.network.send(MsgType.ADD_BOT, config.to_dict())

    def _on_move_submitted(self, payload: dict):
        self.network.send(MsgType.MAKE_MOVE, payload)
        self._update_player_bars()

    def _on_chat_submit(self):
        text = self.message_input.text().strip()
        if not text or not self.network.running:
            return
        msg_type = MsgType.LOBBY_CHAT if self.chat_tabs.currentWidget() == self.lobby_chat_tab else MsgType.GLOBAL_CHAT
        self.network.send(msg_type, [f"{self.network.name}: {text}"])
        self.message_input.clear()

    # ------------------------------------------------------------------ Network slots
    def _on_connected(self):
        if self.network.last_comm_time is None:
            self.network.last_comm_time = monotonic()
        self._status_timer.start()
        self._set_chat_connected(True)
        self._set_in_lobby(False)
        self._update_status_bar()
        self.stacked.setCurrentWidget(self.lobby_list_page)

    def _on_disconnected(self, reason: str):
        self._status_timer.stop()
        self._set_conn_error(reason)
        self._lobby_host = None
        self._lobby_size = 0
        self._lobby_sides = ["white", "black"]
        self.lobby_list_tree.clear()
        self.lobby_players_tree.clear()
        self._set_chat_connected(False)
        self._set_in_lobby(False)
        self._update_lobby_list_buttons()
        self._update_lobby_info_buttons()
        self._update_game_buttons()
        self._update_player_bars()
        self._update_status_bar()
        self.stacked.setCurrentWidget(self.connection_page)

    def _on_lobby_joined(self, info: dict):
        self._lobby_size = int(info.get("size", 0))
        self._lobby_host = info.get("host")
        self._lobby_sides = list(info.get("sides") or ["white", "black"])
        self.lobby_id_label.setText(f"Lobby ID: {info.get('id', '')}")
        self.lobby_type_label.setText(f"Game: {info.get('game_type', '')}")
        self._set_lobby_players(info.get("players", []))
        self._set_in_lobby(True)
        self.stacked.setCurrentWidget(self.lobby_info_page)

    def _on_lobby_updated(self, payload: dict):
        if "host" in payload:
            self._lobby_host = payload.get("host")
        self._set_lobby_players(payload.get("players", []))

    def _on_lobby_left(self, lobbies: list):
        self._lobby_host = None
        self._lobby_size = 0
        self._lobby_sides = ["white", "black"]
        self._set_in_lobby(False)
        self._set_lobby_list(lobbies)
        self.stacked.setCurrentWidget(self.lobby_list_page)

    def _on_game_state(self, state: dict):
        self.board_widget.load_state(state)
        if not self._in_lobby:
            self._set_in_lobby(True)
        self._update_game_buttons()
        self._update_player_bars()
        self.stacked.setCurrentWidget(self.game_page)

    def _on_game_update(self, update: dict):
        if not self.board_widget.apply_update(update):
            self.network.send(MsgType.GAME_STATE)
        self._update_game_buttons()
        self._update_player_bars()

    def _on_game_over(self, result_dict: dict):
        self.board_widget.on_game_over(result_dict)
        self._update_game_buttons()
        self._update_player_bars()

    def _on_move_rejected(self, data: dict):
        self.board_widget.on_move_rejected(data)
        self._update_player_bars()
        self._on_server_messages([data.get("reason", "Move rejected.")])

    def _on_server_messages(self, lines: list[str]):
        target = self.lobby_chat_text if self._in_lobby else self.global_chat_text
        self._append_chat(target, lines, is_system=True)

    def _append_chat(self, widget: QTextEdit, lines: list[str], is_system: bool = False):
        if not lines:
            return
        ts = f"<font color='gray'>[{strftime('%H:%M')}]</font>"
        for line in lines:
            escaped = html.escape(str(line))
            if is_system:
                widget.append(f"{ts} <i><font color='#b26a00'>[Server] {escaped}</font></i>")
            elif ": " in escaped:
                sender, body = escaped.split(": ", 1)
                widget.append(f"{ts} <b>{sender}:</b> {body}")
            else:
                widget.append(f"{ts} {escaped}")
        bar = widget.verticalScrollBar()
        bar.setValue(bar.maximum())

        tab = self.lobby_chat_tab if widget is self.lobby_chat_text else self.global_chat_tab
        idx = self.chat_tabs.indexOf(tab)
        if idx >= 0 and self.chat_tabs.isTabVisible(idx) and self.chat_tabs.currentWidget() != tab:
            self._unread_counts[tab] = self._unread_counts.get(tab, 0) + len(lines)
            self._refresh_chat_tab_titles()

    def _set_chat_connected(self, connected: bool):
        self.message_input.setEnabled(connected)
        self.message_input.setPlaceholderText("Enter message..." if connected else "Connect to chat...")

    def _set_in_lobby(self, in_lobby: bool):
        self._in_lobby = in_lobby
        lobby_idx = self.chat_tabs.indexOf(self.lobby_chat_tab)
        global_idx = self.chat_tabs.indexOf(self.global_chat_tab)
        if lobby_idx >= 0:
            self.chat_tabs.setTabVisible(lobby_idx, in_lobby)
            self.chat_tabs.setTabEnabled(lobby_idx, in_lobby)
        self._unread_counts[self.lobby_chat_tab] = 0
        if in_lobby:
            if lobby_idx >= 0:
                self.chat_tabs.setCurrentIndex(lobby_idx)
        else:
            self.lobby_chat_text.clear()
            if global_idx >= 0:
                self.chat_tabs.setCurrentIndex(global_idx)
        self._refresh_chat_tab_titles()

    def _on_chat_tab_changed(self, index: int):
        widget = self.chat_tabs.widget(index)
        if widget in self._unread_counts:
            self._unread_counts[widget] = 0
            self._refresh_chat_tab_titles()

    def _refresh_chat_tab_titles(self):
        labels = (
            (self.global_chat_tab, "Global Chat"),
            (self.lobby_chat_tab, "Lobby Chat"),
        )
        for tab, base_title in labels:
            idx = self.chat_tabs.indexOf(tab)
            if idx < 0:
                continue
            unread = self._unread_counts.get(tab, 0)
            self.chat_tabs.setTabText(idx, f"{base_title} ({unread})" if unread > 0 else base_title)

    def _set_lobby_list(self, lobbies: list):
        selected = self.lobby_list_tree.selectedItems()
        prev_id = selected[0].data(0, Qt.ItemDataRole.UserRole) if selected else None

        self.lobby_list_tree.clear()
        for entry in lobbies:
            if isinstance(entry, dict):
                lobby_id = str(entry.get("id", ""))
                players = list(entry.get("players", []))
                size = int(entry.get("size", 0))
                game_name = str(entry.get("game_name") or entry.get("game_type", ""))
                live = bool(entry.get("live", False))
            else:
                lobby_id = str(entry[0])
                players = list(entry[1]) if len(entry) > 1 and isinstance(entry[1], list) else []
                size = 0
                game_name = str(entry[2]).capitalize() if len(entry) > 2 else ""
                live = bool(entry[3]) if len(entry) > 3 else False

            slots_text = f"{len(players)}/{size}" if size > 0 else str(len(players))
            players_text = ", ".join(str(p) for p in players) if players else "—"
            is_full = size > 0 and len(players) >= size
            status_text = "In game" if live else ("Full" if is_full else "Waiting")
            can_join = not live and not is_full

            item = QTreeWidgetItem([f"#{lobby_id}", game_name, slots_text, players_text, status_text])
            item.setData(0, Qt.ItemDataRole.UserRole, lobby_id)
            item.setData(0, Qt.ItemDataRole.UserRole + 1, can_join)
            self.lobby_list_tree.addTopLevelItem(item)
            if prev_id is not None and lobby_id == prev_id:
                item.setSelected(True)
        self._update_lobby_list_buttons()

    @staticmethod
    def _side_icon(side: str) -> QIcon:
        if not side:
            return QIcon()
        pixmap = QPixmap(14, 14)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setPen(QPen(QColor("#333333"), 1.2))
        painter.setBrush(QColor("#ffffff") if side == "white" else QColor("#222222"))
        painter.drawEllipse(QRectF(2.0, 2.0, 10.0, 10.0))
        painter.end()
        return QIcon(pixmap)

    def _set_lobby_players(self, players: list):
        selected = self.lobby_players_tree.selectedItems()
        prev_name = selected[0].data(0, Qt.ItemDataRole.UserRole) if selected else None

        self.lobby_players_tree.clear()
        side_labels = {"": "— None", "white": "White", "black": "Black"}
        taken_by_others = {
            str(row[1])
            for row in players
            if len(row) > 1 and row[1] and str(row[0]) != self.network.name
        }

        for row in players:
            raw_name = str(row[0]) if row else ""
            side_text = str(row[1]) if len(row) > 1 else ""
            display_name = f"{raw_name} (Host)" if self._lobby_host and raw_name == self._lobby_host else raw_name

            if raw_name == self.network.name:
                item = QTreeWidgetItem([display_name, ""])
                item.setData(0, Qt.ItemDataRole.UserRole, raw_name)
                item.setData(1, Qt.ItemDataRole.UserRole, side_text)
                self.lobby_players_tree.addTopLevelItem(item)

                combo = QComboBox(self.lobby_players_tree)
                combo.addItem(side_labels[""], "")
                for s in self._lobby_sides:
                    combo.addItem(self._side_icon(s), side_labels.get(s, s.capitalize()), s)
                    if s in taken_by_others:
                        model_item = combo.model().item(combo.count() - 1)
                        if model_item is not None:
                            model_item.setEnabled(False)
                idx = combo.findData(side_text)
                if idx >= 0:
                    combo.setCurrentIndex(idx)
                combo.activated.connect(lambda _i, cb=combo: self._on_side_changed(cb))
                self.lobby_players_tree.setItemWidget(item, 1, combo)
            else:
                side_display = side_labels.get(side_text, side_text.capitalize() if side_text else side_labels[""])
                item = QTreeWidgetItem([display_name, side_display])
                icon = self._side_icon(side_text)
                if not icon.isNull():
                    item.setIcon(1, icon)
                item.setData(0, Qt.ItemDataRole.UserRole, raw_name)
                item.setData(1, Qt.ItemDataRole.UserRole, side_text)
                self.lobby_players_tree.addTopLevelItem(item)

            if prev_name is not None and raw_name == prev_name:
                self.lobby_players_tree.setCurrentItem(item)

        count = len(players)
        if self._lobby_size > 0:
            self.lobby_size_label.setText(f"Players: {count}/{self._lobby_size}")
        else:
            self.lobby_size_label.setText(f"Size: {count}")
        self._update_lobby_info_buttons()

    def _update_lobby_list_buttons(self):
        selected = self.lobby_list_tree.selectedItems()
        can_join = bool(selected) and bool(selected[0].data(0, Qt.ItemDataRole.UserRole + 1))
        self.join_lobby_btn.setEnabled(can_join)

    def _update_lobby_info_buttons(self):
        is_host = self._lobby_host is not None and self._lobby_host == self.network.name
        count = self.lobby_players_tree.topLevelItemCount()
        is_full = self._lobby_size > 0 and count >= self._lobby_size
        all_have_side = count > 0 and all(
            bool(self.lobby_players_tree.topLevelItem(i).data(1, Qt.ItemDataRole.UserRole))
            for i in range(count)
        )
        self.start_lobby_btn.setEnabled(is_host and is_full and all_have_side)
        self.add_bot_btn.setEnabled(is_host and not is_full)
        selected = self.lobby_players_tree.selectedItems()
        target_name = None
        if selected:
            target_name = selected[0].data(0, Qt.ItemDataRole.UserRole) or selected[0].text(0)
        self.kick_player_btn.setEnabled(
            is_host and target_name is not None and target_name != self.network.name
        )

    def _update_game_buttons(self):
        ctrl = self.board_widget.controller
        is_over = ctrl.result is not None
        self.resign_btn.setEnabled(not is_over and ctrl.my_side is not None)
        self.back_to_lobbies_btn.setEnabled(is_over)

    def _update_player_bars(self):
        ctrl = self.board_widget.controller
        bars = (
            (self.top_player_name, self.top_player_turn),
            (self.bottom_player_name, self.bottom_player_turn),
        )
        if ctrl.board is None:
            for name_lbl, turn_lbl in bars:
                name_lbl.setText("")
                turn_lbl.setText("")
            return

        sides = (Side.WHITE, Side.BLACK) if ctrl.my_side == Side.BLACK else (Side.BLACK, Side.WHITE)
        for side, (name_lbl, turn_lbl) in zip(sides, bars):
            dot = "○" if side == Side.WHITE else "●"
            name = html.escape(ctrl.players.get(str(side), side.capitalize()))
            if ctrl.my_side == side:
                name = f"{name} (You)"

            is_active = ctrl.result is None and ctrl.board.current_side == side
            name_lbl.setText(f"<b>{dot} {name}</b>" if is_active else f"{dot} {name}")

            sim_count = ctrl.last_bot_simulated_moves.get(side)
            stats_html = f"<font color='gray'>Simulated: <b>{sim_count:,}</b> moves</font>" if sim_count is not None else ""

            if not is_active:
                turn_html = stats_html
            elif ctrl.awaiting_server and ctrl.my_side == side:
                turn_html = "<i><font color='gray'>Sending...</font></i>"
            else:
                if side in ctrl.bot_sides:
                    turn_html = "<i><font color='#b26a00'>Bot thinking...</font></i>"
                    if stats_html:
                        turn_html = f"{stats_html} | {turn_html}"
                elif ctrl.my_side == side:
                    turn_html = "<b><font color='green'>Your turn</font></b>"
                else:
                    turn_html = "<b><font color='green'>Turn</font></b>"
                if hasattr(ctrl.board, "is_in_check") and ctrl.board.is_in_check(side):
                    turn_html += " <font color='red'><b>CHECK!</b></font>"
            turn_lbl.setText(turn_html)

    def _update_status_bar(self):
        if not self.network.running:
            self.status_conn_label.setText("<font color='gray'>Disconnected</font>")
            self.status_comm_label.setText("")
            return

        host = html.escape(self.network.ip or self.ip_input.text().strip())
        port = self.network.port or self.port_input.value()
        user = html.escape(self.network.name)
        self.status_conn_label.setText(f"Server: <b>{host}:{port}</b> | User: <b>{user}</b>")

        if self.network.last_comm_time is None:
            ago = "—"
        else:
            elapsed = max(0, int(monotonic() - self.network.last_comm_time))
            if elapsed < 60:
                ago = f"{elapsed}s ago"
            elif elapsed < 3600:
                mins, secs = divmod(elapsed, 60)
                ago = f"{mins}m {secs:02d}s ago"
            else:
                hours, rem = divmod(elapsed, 3600)
                mins = rem // 60
                ago = f"{hours}h {mins:02d}m ago"
        self.status_comm_label.setText(f"Last server comm: <b>{ago}</b>")

    def closeEvent(self, event):
        self._status_timer.stop()
        self._save_settings()
        if self.network.running:
            self.network.disconnect_from_server()
        event.accept()
