from PyQt6.QtCore import QRectF, QSize, Qt, pyqtSignal
from PyQt6.QtGui import QIcon, QPainter
from PyQt6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from client.controller import GameController
from client.renderers import BoardRenderer, CheckersRenderer, ChessRenderer
from shared.types import GameType

RENDERERS: dict[GameType, type[BoardRenderer]] = {
    GameType.CHESS: ChessRenderer,
    GameType.CHECKERS: CheckersRenderer,
}


class BoardWidget(QWidget):
    """QPainter-based widget hosting a GameController and a game-specific BoardRenderer."""

    move_submitted = pyqtSignal(dict)
    status_changed = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setMinimumSize(320, 320)
        self.controller = GameController()
        self.renderer: BoardRenderer | None = None

    def load_state(self, state: dict):
        self.controller.load_state(state)
        if self.controller.game_def is not None:
            renderer_cls = RENDERERS[self.controller.game_def.game_type]
            self.renderer = renderer_cls()
        self.status_changed.emit(self.controller.status_text())
        self.update()

    def apply_update(self, update: dict) -> bool:
        ok = self.controller.apply_update(update)
        self.status_changed.emit(self.controller.status_text())
        self.update()
        return ok

    def on_move_rejected(self, data: dict):
        self.controller.on_move_rejected(data)
        self.status_changed.emit(self.controller.status_text())
        self.update()

    def on_game_over(self, result_dict: dict):
        self.controller.on_game_over(result_dict)
        self.status_changed.emit(self.controller.status_text())
        self.update()

    def paintEvent(self, event):
        if self.renderer is None or self.controller.board is None:
            return
        rect = QRectF(self.rect())
        painter = QPainter(self)
        self.renderer.draw(painter, rect, self.controller)
        if self.controller.result is not None:
            self.renderer.draw_game_over_overlay(painter, self.renderer.board_rect(rect), self.controller.result)
        painter.end()

    def mousePressEvent(self, event):
        if event.button() != Qt.MouseButton.LeftButton:
            return
        if self.renderer is None or self.controller.board is None:
            return
        pos = self.renderer.square_at(
            event.position().x(),
            event.position().y(),
            QRectF(self.rect()),
            self.controller.board.size,
            self.controller.my_side,
        )
        if pos is None:
            return
        payload = self.controller.handle_square_click(pos, choose_option_cb=self._choose_option)
        self.status_changed.emit(self.controller.status_text())
        self.update()
        if payload is not None:
            self.move_submitted.emit(payload)

    def _choose_option(self, options):
        dialog = QDialog(self)
        is_promo = any(getattr(opt, "promotion", None) for opt in options)
        dialog.setWindowTitle("Promote Pawn" if is_promo else "Choose Move")
        layout = QVBoxLayout(dialog)
        prompt = QLabel("Select promotion piece:" if is_promo else "Select an option:", dialog)
        prompt.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(prompt)

        row = QHBoxLayout()
        chosen = None
        for opt in options:
            btn = QToolButton(dialog)
            btn.setText(opt.label())
            btn.setMinimumSize(72, 76)
            promo = getattr(opt, "promotion", None)
            if promo and self.controller.board is not None and hasattr(self.renderer, "get_piece_pixmap"):
                pixmap = self.renderer.get_piece_pixmap(self.controller.board.current_side, promo)
                if not pixmap.isNull():
                    btn.setIcon(QIcon(pixmap))
                    btn.setIconSize(QSize(48, 48))
                    btn.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
            btn.clicked.connect(lambda _checked=False, option=opt: _select(option))
            row.addWidget(btn)

        def _select(option):
            nonlocal chosen
            chosen = option
            dialog.accept()

        layout.addLayout(row)
        cancel_btn = QPushButton("Cancel", dialog)
        cancel_btn.clicked.connect(dialog.reject)
        layout.addWidget(cancel_btn)

        return chosen if dialog.exec() == QDialog.DialogCode.Accepted else None
