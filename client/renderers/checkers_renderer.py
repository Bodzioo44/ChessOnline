from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QPainter, QPen, QPolygonF

from client.renderers.base import BoardRenderer
from shared.types import Side

LIGHT_SQUARE = QColor("#EED8B8")
DARK_SQUARE = QColor("#6E472B")
LAST_MOVE_TINT = QColor(246, 246, 105, 105)
SELECTED_TINT = QColor(45, 165, 90, 150)
BREADCRUMB_TINT = QColor(70, 190, 120, 110)
LEGAL_HINT = QColor(45, 200, 110, 190)
WHITE_PIECE = QColor("#F5F2EB")
WHITE_RIM = QColor("#B8B0A2")
BLACK_PIECE = QColor("#25262B")
BLACK_RIM = QColor("#555863")
CROWN_GOLD = QColor("#E7B432")


class CheckersRenderer(BoardRenderer):
    def draw(self, painter: QPainter, rect: QRectF, controller) -> None:
        board = controller.board
        if board is None:
            return

        area = self.board_rect(rect)
        sq = area.width() / board.size
        perspective = controller.my_side
        last_move = set(controller.last_move_path)
        selected_path = controller.selected_path
        selected_end = selected_path[-1] if selected_path else None
        breadcrumbs = set(selected_path[:-1])
        targets = set(controller.highlighted_squares())

        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        for row in range(board.size):
            for col in range(board.size):
                v_row, v_col = self.board_to_view(row, col, board.size, perspective)
                tile = QRectF(area.x() + v_col * sq, area.y() + v_row * sq, sq, sq)
                painter.fillRect(tile, LIGHT_SQUARE if (row + col) % 2 == 0 else DARK_SQUARE)

                if (row, col) in last_move:
                    painter.fillRect(tile, LAST_MOVE_TINT)
                if (row, col) in breadcrumbs:
                    painter.fillRect(tile, BREADCRUMB_TINT)
                if (row, col) == selected_end:
                    painter.fillRect(tile, SELECTED_TINT)

                piece = board.board[row][col]
                if piece is not None:
                    self._draw_piece(painter, tile, sq, piece)

                if (row, col) in targets:
                    radius = sq * 0.18
                    painter.setPen(Qt.PenStyle.NoPen)
                    painter.setBrush(LEGAL_HINT)
                    painter.drawEllipse(tile.center(), radius, radius)

        self.draw_coordinates(painter, area, board.size, perspective, LIGHT_SQUARE, DARK_SQUARE)

    def _draw_piece(self, painter: QPainter, tile: QRectF, sq: float, piece):
        center = tile.center()
        outer_r = sq * 0.38
        inner_r = sq * 0.28
        fill = WHITE_PIECE if piece.side == Side.WHITE else BLACK_PIECE
        rim = WHITE_RIM if piece.side == Side.WHITE else BLACK_RIM

        painter.setPen(QPen(rim, max(1.5, sq * 0.04)))
        painter.setBrush(fill)
        painter.drawEllipse(center, outer_r, outer_r)

        painter.setPen(QPen(rim, max(1.0, sq * 0.025)))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawEllipse(center, inner_r, inner_r)

        if piece.symbol == "Q":
            cx, cy = center.x(), center.y()
            w = sq * 0.24
            h = sq * 0.18
            crown = QPolygonF([
                QPointF(cx - w, cy + h * 0.6),
                QPointF(cx - w, cy - h * 0.5),
                QPointF(cx - w * 0.4, cy + h * 0.05),
                QPointF(cx, cy - h * 0.8),
                QPointF(cx + w * 0.4, cy + h * 0.05),
                QPointF(cx + w, cy - h * 0.5),
                QPointF(cx + w, cy + h * 0.6),
            ])
            painter.setPen(QPen(QColor("#8E6B13"), max(1.0, sq * 0.025)))
            painter.setBrush(CROWN_GOLD)
            painter.drawPolygon(crown)
