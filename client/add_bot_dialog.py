from pathlib import Path

from PyQt6 import uic
from PyQt6.QtWidgets import QDialog

from bots.base import BotConfig
from bots.factory import list_algorithms

UI_PATH = Path(__file__).resolve().parent / "ui" / "add_bot_dialog.ui"


class AddBotDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        uic.loadUi(str(UI_PATH), self)

        self.algorithm_combo.addItems(list_algorithms())
        self.button_box.accepted.connect(self.accept)
        self.button_box.rejected.connect(self.reject)

    def bot_config(self) -> BotConfig:
        seed_text = self.seed_input.text().strip()
        seed = int(seed_text) if seed_text else None
        return BotConfig(
            algorithm=self.algorithm_combo.currentText(),
            depth=self.depth_spin.value(),
            seed=seed,
        )
