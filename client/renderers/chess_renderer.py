from pathlib import Path

from PyQt6.QtCore import QRectF, Qt
from PyQt6.QtGui import QColor, QPainter, QPen, QPixmap

from client.renderers.base import BoardRenderer
from shared.types import Side

LIGHT_SQUARE = QColor("#F0D9B5")
DARK_SQUARE = QColor("#B58863")
LAST_MOVE_TINT = QColor(246, 246, 105, 110)
SELECTED_TINT = QColor(20, 85, 30, 120)
CHECK_TINT = QColor(220, 40, 40, 160)
LEGAL_HINT = QColor(20, 85, 30, 130)

PIECE_FILES = {
    (Side.WHITE, "P"): "white_pawn.png",
    (Side.WHITE, "R"): "white_rook.png",
    (Side.WHITE, "N"): "white_knight.png",
    (Side.WHITE, "B"): "white_bishop.png",
    (Side.WHITE, "Q"): "white_queen.png",
    (Side.WHITE, "K"): "white_king.png",
    (Side.BLACK, "P"): "black_pawn.png",
    (Side.BLACK, "R"): "black_rook.png",
    (Side.BLACK, "N"): "black_knight.png",
    (Side.BLACK, "B"): "black_bishop.png",
    (Side.BLACK, "Q"): "black_queen.png",
    (Side.BLACK, "K"): "black_king.png",
}


class ChessRenderer(BoardRenderer):
    def __init__(self):
        self._pixmaps: dict[tuple[Side, str], QPixmap] = {}
        self._assets_dir = Path(__file__).resolve().parents[2] / "assets" / "img"

    def get_piece_pixmap(self, side: Side, symbol: str) -> QPixmap:
        key = (side, symbol)
        if key not in self._pixmaps:
            filename = PIECE_FILES.get(key, "")
            path = self._assets_dir / filename
            self._pixmaps[key] = QPixmap(str(path)) if path.is_file() else QPixmap()
        return self._pixmaps[key]

    def draw(self, painter: QPainter, rect: QRectF, controller) -> None:
        board = controller.board
        if board is None:
            return

        area = self.board_rect(rect)
        sq = area.width() / board.size
        perspective = controller.my_side
        last_move = set(controller.last_move_path)
        selected = set(controller.selected_path)
        targets = set(controller.highlighted_squares())

        checked_king_pos = None
        if board.is_in_check(board.current_side):
            king = board.kings[board.current_side]
            checked_king_pos = (king.row, king.col)

        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)

        for row in range(board.size):
            for col in range(board.size):
                v_row, v_col = self.board_to_view(row, col, board.size, perspective)
                tile = QRectF(area.x() + v_col * sq, area.y() + v_row * sq, sq, sq)
                painter.fillRect(tile, LIGHT_SQUARE if (row + col) % 2 == 0 else DARK_SQUARE)

                if (row, col) in last_move:
                    painter.fillRect(tile, LAST_MOVE_TINT)
                if (row, col) == checked_king_pos:
                    painter.fillRect(tile, CHECK_TINT)
                if (row, col) in selected:
                    painter.fillRect(tile, SELECTED_TINT)

                piece = board.board[row][col]
                if piece is not None:
                    pixmap = self.get_piece_pixmap(piece.side, piece.symbol)
                    margin = sq * 0.1
                    target_rect = QRectF(tile.x() + margin, tile.y() + margin, sq - 2 * margin, sq - 2 * margin)
                    if not pixmap.isNull():
                        painter.drawPixmap(target_rect.toRect(), pixmap)

                if (row, col) in targets:
                    if piece is None:
                        radius = sq * 0.16
                        painter.setPen(Qt.PenStyle.NoPen)
                        painter.setBrush(LEGAL_HINT)
                        painter.drawEllipse(tile.center(), radius, radius)
                    else:
                        painter.setPen(QPen(LEGAL_HINT, max(2.0, sq * 0.08)))
                        painter.setBrush(Qt.BrushStyle.NoBrush)
                        inset = sq * 0.08
                        painter.drawEllipse(tile.adjusted(inset, inset, -inset, -inset))

        self.draw_coordinates(painter, area, board.size, perspective, LIGHT_SQUARE, DARK_SQUARE)
