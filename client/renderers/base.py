from abc import ABC, abstractmethod

from PyQt6.QtCore import QRectF
from PyQt6.QtGui import QPainter

from games.base.move import Position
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

    @abstractmethod
    def draw(self, painter: QPainter, rect: QRectF, controller) -> None:
        pass
