from abc import ABC, abstractmethod
from Assets.constants import Color

class Board(ABC):
    def __init__(self):
        self.board = self.create_board()

    @abstractmethod
    def get_legal_moves(self, Color: Color) -> list:
        pass

    @abstractmethod
    def make_move(self, piece: object, move:tuple):
        pass

    @abstractmethod
    def undo_move(self):
        pass

    @abstractmethod
    def is_game_over(self) -> bool:
        pass

    @abstractmethod
    def get_winner(self) -> Color | None:
        pass

    @abstractmethod
    def evaluate(self, color: Color) -> int:
        pass

    @abstractmethod
    def create_board(self):
        pass
