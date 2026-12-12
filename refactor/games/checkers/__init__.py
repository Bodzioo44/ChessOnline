from games.checkers.checkers_board import CheckersBoard
from games.checkers.checkers_move import CheckersMove
from games.registry import GameDefinition
from shared.types import GameType, Side

GAME_DEFINITION = GameDefinition(
    game_type=GameType.CHECKERS,
    display_name="Checkers",
    board_cls=CheckersBoard,
    move_cls=CheckersMove,
    sides=(Side.WHITE, Side.BLACK),
)

__all__ = ["CheckersBoard", "CheckersMove", "GAME_DEFINITION"]
