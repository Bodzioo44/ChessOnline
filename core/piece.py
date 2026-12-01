from abc import ABC, abstractmethod
from Assets.constants import Color, Player_Color, TileState


class Piece(ABC):
    def __init__(self, row:int, col:int, color:Player_Color):
        self.row = row
        self.col = col
        self.color = color
        self.assign_color_values()

    @abstractmethod
    def assign_color_values(self):
        pass


    def get_possible_moves(self, board) -> list:
        possible_moves = []
        for direction in self.directions:
            for i in range(1, 8):
                new_row = self.row + direction[0] * i
                new_col = self.col + direction[1] * i
                tile_state = board.check_tile(new_row, new_col, self.color)
                if tile_state == TileState.INVALID:
                    break
                elif tile_state == TileState.EMPTY:
                    possible_moves.append((new_row, new_col))
                elif tile_state == TileState.ENEMY:
                    possible_moves.append((new_row, new_col))
                    break
        possible_moves.sort(key=lambda move: (move[0], move[1]))
        return possible_moves

    def move_to(self, row:int, col:int):
        self.row = row
        self.col = col

    @abstractmethod
    def name(self) -> str:
        pass

    def move_to(self, row:int, col:int):
        self.row = row
        self.col = col

    def position(self) -> tuple:
        return (self.row, self.col)
    
    def name(self):
        return self.__class__.__name__
    
    #returns this instead of memory address
    def __repr__(self):
        return f"<{self.color.name} {self.__class__.__name__} at: {self.row}, {self.col}>"

