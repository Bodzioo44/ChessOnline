from bots.alphabeta import AlphaBetaBot
from bots.base import Bot, BotConfig
from bots.minimax import MinimaxBot

BOT_ALGORITHMS: dict[str, type[Bot]] = {
    "minimax": MinimaxBot,
    "alphabeta": AlphaBetaBot,
}


def list_algorithms() -> list[str]:
    return list(BOT_ALGORITHMS.keys())


def create_bot(config: BotConfig) -> Bot:
    algorithm = config.algorithm.lower()
    if algorithm not in BOT_ALGORITHMS:
        raise ValueError(f"Unknown bot algorithm '{config.algorithm}', available: {list_algorithms()}")
    return BOT_ALGORITHMS[algorithm](config)
