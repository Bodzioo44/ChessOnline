from concurrent.futures import Future, ProcessPoolExecutor
from dataclasses import dataclass

from bots.base import BotConfig
from bots.factory import create_bot
from games.registry import get_game_definition


def run_bot_job(game_type_name: str, board_dict: dict, config_dict: dict) -> dict:
    """Top-level picklable worker entry point for ProcessPoolExecutor."""
    game_def = get_game_definition(game_type_name)
    board = game_def.board_cls.from_dict(board_dict)
    config = BotConfig.from_dict(config_dict)
    bot = create_bot(config)
    result = bot.search(board, board.current_side)
    return {
        "move": result.move.to_dict(),
        "simulated_moves": max(0, result.nodes - 1),
    }


@dataclass
class _PendingJob:
    lobby_id: int
    ply: int
    future: Future


class BotWorker:
    """Runs bot searches asynchronously without blocking the server select loop."""

    def __init__(self, max_workers: int | None = None):
        self._max_workers = max_workers
        self._executor = None
        self._jobs: dict[int, _PendingJob] = {}

    def _get_executor(self):
        if self._executor is None:
            self._executor = ProcessPoolExecutor(max_workers=self._max_workers)
        return self._executor

    def submit(
        self,
        lobby_id: int,
        ply: int,
        game_type_name: str,
        board_dict: dict,
        config: BotConfig,
    ):
        existing = self._jobs.get(lobby_id)
        if existing is not None and existing.ply == ply:
            return
        if existing is not None:
            existing.future.cancel()
        future = self._get_executor().submit(run_bot_job, game_type_name, board_dict, config.to_dict())
        self._jobs[lobby_id] = _PendingJob(lobby_id=lobby_id, ply=ply, future=future)

    def poll(self) -> list[tuple[int, int, dict | None, str | None]]:
        """Returns list of (lobby_id, ply, move_dict, error) for completed jobs."""
        done_ids = [lid for lid, job in self._jobs.items() if job.future.done()]
        completed = []
        for lid in done_ids:
            job = self._jobs.pop(lid)
            try:
                move_dict = job.future.result()
                completed.append((lid, job.ply, move_dict, None))
            except Exception as error:
                completed.append((lid, job.ply, None, str(error)))
        return completed

    def cancel(self, lobby_id: int):
        job = self._jobs.pop(lobby_id, None)
        if job is not None:
            job.future.cancel()

    def has_pending(self) -> bool:
        return bool(self._jobs)

    def shutdown(self):
        for job in self._jobs.values():
            job.future.cancel()
        self._jobs.clear()
        if self._executor is not None:
            self._executor.shutdown(wait=False, cancel_futures=True)
            self._executor = None
