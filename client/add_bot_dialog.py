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
        self.algorithm_combo.setCurrentText(BotConfig().algorithm)
        self.randomize_moves_check.toggled.connect(self._on_randomize_toggled)
        self._on_randomize_toggled(self.randomize_moves_check.isChecked())
        self.button_box.accepted.connect(self.accept)
        self.button_box.rejected.connect(self.reject)

    def _on_randomize_toggled(self, checked: bool):
        self.seed_label.setEnabled(checked)
        self.seed_input.setEnabled(checked)

    def bot_config(self) -> BotConfig:
        randomize = self.randomize_moves_check.isChecked()
        seed_text = self.seed_input.text().strip()
        seed = int(seed_text) if randomize and seed_text else None
        return BotConfig(
            algorithm=self.algorithm_combo.currentText(),
            depth=self.depth_spin.value(),
            seed=seed,
            move_ordering=self.move_ordering_check.isChecked(),
            move_cache=self.move_cache_check.isChecked(),
            randomize_moves=randomize,
        )
