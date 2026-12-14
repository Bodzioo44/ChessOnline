from shared.types import Side


class Player:
    is_bot: bool = False

    def __init__(self, name: str, sock):
        self.name = name
        self.sock = sock
        self.side: Side | None = None
        self.lobby = None

    def __repr__(self):
        return f"<{self.name}, side {self.side} with sock {self.sock}>"

    def get_info(self) -> list:
        side_name = str(self.side) if self.side is not None else ""
        return [self.name, side_name]

    def join_lobby(self, lobby):
        self.lobby = lobby

    def leave_lobby(self):
        self.lobby = None
        self.side = None

    def reconnect(self, sock):
        self.sock = sock


class BotPlayer(Player):
    is_bot: bool = True

    def __init__(self, name: str, bot_config):
        super().__init__(name, sock=None)
        self.bot_config = bot_config

    def __repr__(self):
        return f"<Bot {self.name}, side {self.side}, config={self.bot_config}>"
