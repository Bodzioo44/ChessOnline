from abc import ABC, abstractmethod

from PyQt6.QtCore import QRectF, Qt
from PyQt6.QtGui import QColor, QFont, QPainter, QPen

from games.base.move import Position
from games.base.result import GameResult
from shared.types import Side


class BoardRenderer(ABC):
    @staticmethod
    def board_to_view(row: int, col: int, board_size: int, perspective: Side | None) -> tuple[int, int]:
        if perspective == Side.BLACK:
            return board_size - 1 - row, board_size - 1 - col
        return row, col

    @staticmethod
    def view_to_board(view_row: int, view_col: int, board_size: int, perspective: Side | None) -> tuple[int, int]:
        if perspective == Side.BLACK:
            return board_size - 1 - view_row, board_size - 1 - view_col
        return view_row, view_col

    @staticmethod
    def board_rect(rect: QRectF) -> QRectF:
        side = min(rect.width(), rect.height())
        left = rect.x() + (rect.width() - side) / 2.0
        top = rect.y() + (rect.height() - side) / 2.0
        return QRectF(left, top, side, side)

    def square_at(self, x: float, y: float, rect: QRectF, board_size: int, perspective: Side | None) -> Position | None:
        area = self.board_rect(rect)
        if not area.contains(x, y):
            return None
        sq = area.width() / board_size
        view_col = int((x - area.x()) // sq)
        view_row = int((y - area.y()) // sq)
        if not (0 <= view_row < board_size and 0 <= view_col < board_size):
            return None
        return self.view_to_board(view_row, view_col, board_size, perspective)

    def draw_coordinates(
        self,
        painter: QPainter,
        area: QRectF,
        board_size: int,
        perspective: Side | None,
        light_color: QColor,
        dark_color: QColor,
    ) -> None:
        sq = area.width() / board_size
        pad = max(2.0, sq * 0.06)
        font = QFont(painter.font())
        font.setBold(True)
        font.setPixelSize(max(9, int(sq * 0.18)))
        painter.setFont(font)

        for view_row in range(board_size):
            row, col = self.view_to_board(view_row, 0, board_size, perspective)
            tile = QRectF(area.x(), area.y() + view_row * sq, sq, sq)
            painter.setPen(dark_color if (row + col) % 2 == 0 else light_color)
            painter.drawText(
                tile.adjusted(pad, pad, -pad, -pad),
                Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft,
                str(board_size - row),
            )

        bottom_view_row = board_size - 1
        for view_col in range(board_size):
            row, col = self.view_to_board(bottom_view_row, view_col, board_size, perspective)
            tile = QRectF(area.x() + view_col * sq, area.y() + bottom_view_row * sq, sq, sq)
            painter.setPen(dark_color if (row + col) % 2 == 0 else light_color)
            painter.drawText(
                tile.adjusted(pad, pad, -pad, -pad),
                Qt.AlignmentFlag.AlignBottom | Qt.AlignmentFlag.AlignRight,
                chr(ord("a") + col),
            )

    def draw_game_over_overlay(self, painter: QPainter, area: QRectF, result: GameResult) -> None:
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.fillRect(area, QColor(0, 0, 0, 95))

        banner_w = area.width() * 0.78
        banner_h = max(72.0, area.height() * 0.22)
        banner = QRectF(
            area.x() + (area.width() - banner_w) / 2.0,
            area.y() + (area.height() - banner_h) / 2.0,
            banner_w,
            banner_h,
        )
        painter.setPen(QPen(QColor(220, 220, 220, 140), 1.5))
        painter.setBrush(QColor(25, 27, 32, 230))
        painter.drawRoundedRect(banner, 10, 10)

        title = "Draw" if result.is_draw else f"{result.winner.capitalize()} Wins!"
        subtitle = result.reason.replace("_", " ").capitalize()

        title_rect = QRectF(banner.x() + 12, banner.y() + 8, banner.width() - 24, banner.height() * 0.5 - 4)
        sub_rect = QRectF(banner.x() + 12, banner.center().y(), banner.width() - 24, banner.height() * 0.5 - 8)

        title_font = QFont(painter.font())
        title_font.setBold(True)
        title_font.setPixelSize(max(15, int(area.width() * 0.055)))
        painter.setFont(title_font)
        painter.setPen(QColor("#FFFFFF"))
        painter.drawText(title_rect, Qt.AlignmentFlag.AlignCenter, title)

        sub_font = QFont(painter.font())
        sub_font.setBold(False)
        sub_font.setPixelSize(max(11, int(area.width() * 0.033)))
        painter.setFont(sub_font)
        painter.setPen(QColor("#D0D4DC"))
        painter.drawText(sub_rect, Qt.AlignmentFlag.AlignCenter, subtitle)
        painter.restore()

    @abstractmethod
    def draw(self, painter: QPainter, rect: QRectF, controller) -> None:
        pass
