from pathlib import Path

from PyQt6.QtCore import QRectF, Qt
from PyQt6.QtGui import QColor, QPainter, QPen, QPixmap
from PyQt6.QtSvg import QSvgRenderer

from client.renderers.base import BoardRenderer
from shared.types import Side

LIGHT_SQUARE = QColor("#F0D9B5")
DARK_SQUARE = QColor("#B58863")
LAST_MOVE_TINT = QColor(246, 246, 105, 110)
SELECTED_TINT = QColor(20, 85, 30, 120)
CHECK_TINT = QColor(220, 40, 40, 160)
LEGAL_HINT = QColor(20, 85, 30, 130)

PIECE_FILES = {
    (Side.WHITE, "P"): "white_pawn.svg",
    (Side.WHITE, "R"): "white_rook.svg",
    (Side.WHITE, "N"): "white_knight.svg",
    (Side.WHITE, "B"): "white_bishop.svg",
    (Side.WHITE, "Q"): "white_queen.svg",
    (Side.WHITE, "K"): "white_king.svg",
    (Side.BLACK, "P"): "black_pawn.svg",
    (Side.BLACK, "R"): "black_rook.svg",
    (Side.BLACK, "N"): "black_knight.svg",
    (Side.BLACK, "B"): "black_bishop.svg",
    (Side.BLACK, "Q"): "black_queen.svg",
    (Side.BLACK, "K"): "black_king.svg",
}


class ChessRenderer(BoardRenderer):
    def __init__(self):
        self._renderers: dict[tuple[Side, str], QSvgRenderer] = {}
        self._assets_dir = Path(__file__).resolve().parents[2] / "assets" / "svg"

    def _get_renderer(self, side: Side, symbol: str) -> QSvgRenderer | None:
        key = (side, symbol)
        if key not in self._renderers:
            filename = PIECE_FILES.get(key, "")
            path = self._assets_dir / filename
            if not path.is_file():
                return None
            renderer = QSvgRenderer(str(path))
            if not renderer.isValid():
                return None
            self._renderers[key] = renderer
        return self._renderers[key]

    def get_piece_pixmap(self, side: Side, symbol: str, size: int = 96) -> QPixmap:
        renderer = self._get_renderer(side, symbol)
        if renderer is None:
            return QPixmap()
        pixmap = QPixmap(size, size)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        renderer.render(painter, QRectF(0, 0, size, size))
        painter.end()
        return pixmap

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
                    svg = self._get_renderer(piece.side, piece.symbol)
                    if svg is not None:
                        margin = sq * 0.06
                        target_rect = QRectF(tile.x() + margin, tile.y() + margin, sq - 2 * margin, sq - 2 * margin)
                        svg.render(painter, target_rect)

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
