"""Registry of supported games. Server, bots and client ask the registry instead of matching GameType everywhere"""

from dataclasses import dataclass
from shared.types import GameType, Side

@dataclass(frozen=True)
class GameDefinition:
    game_type: GameType
    display_name: str
    board_cls: type
    move_cls: type
    sides: tuple[Side, ...]

    @property
    def player_count(self) -> int:
        return len(self.sides)

    def new_board(self, options: dict | None = None):
        return self.board_cls(options)

    def default_options(self) -> dict:
        return self.board_cls.default_options()


_REGISTRY: dict[GameType, GameDefinition] | None = None


def _load_definitions() -> dict[GameType, GameDefinition]:
    from games.chess import GAME_DEFINITION as chess
    from games.checkers import GAME_DEFINITION as checkers
    return {d.game_type: d for d in (chess, checkers)}


def get_registry() -> dict[GameType, GameDefinition]:
    global _REGISTRY
    if _REGISTRY is None:
        _REGISTRY = _load_definitions()
    return _REGISTRY


def list_games() -> list[GameDefinition]:
    return list(get_registry().values())


def get_game_definition(game_type: GameType | str) -> GameDefinition:
    try:
        game_type = GameType(game_type)
    except ValueError:
        raise ValueError(f"Unknown game type: {game_type}") from None
    try:
        return get_registry()[game_type]
    except KeyError:
        raise ValueError(f"Game type {game_type} is not supported yet") from None
