from games.chess.chess_board import ChessBoard
from games.chess.chess_move import ChessMove
from games.registry import GameDefinition
from shared.types import GameType, Side

GAME_DEFINITION = GameDefinition(
    game_type=GameType.CHESS,
    display_name="Chess",
    board_cls=ChessBoard,
    move_cls=ChessMove,
    sides=(Side.WHITE, Side.BLACK),
)

__all__ = ["ChessBoard", "ChessMove", "GAME_DEFINITION"]
