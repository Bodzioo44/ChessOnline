from enum import Enum
import socket

def get_local_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        s.connect(('10.255.255.255', 1))
        IP = s.getsockname()[0]
    except Exception:
        IP = '127.0.0.1'
    finally:
        s.close()
    return IP


class TileState(Enum):
    EMPTY = 0
    INVALID = 1
    ENEMY = 2

#Colors are used for pygame visuals.
class Color(tuple, Enum):
    WHITE = (255, 255, 255)
    BLACK = (0, 0, 0)
    ORANGE = (255, 106, 0)
    BLUE = (1, 255, 12)
    GREY = (128, 128, 128)
    RED = (255, 0 , 0)

class Player_Color(Enum):
    WHITE = 0
    BLACK = 1
    ORANGE = 2
    BLUE = 3

#Whats wrong with python enum? You cant even assign same value to different key.
class Game_Type(tuple, Enum):
    Chess_4 = ("Chess_4", 4)
    Checkers_2 = ("Checkers_2", 2)
    Chess_2 = ("Chess_2", 2)


class API(Enum):
    Create_Lobby = "Create_Lobby"
    Join_Lobby = "Join_Lobby"
    Leave_Lobby = "Leave_Lobby"
    Start_Lobby = "Start_Lobby"
    Remove_Lobby = "Remove_Lobby"
    
    Game_Update = "Game_Update"
    
    Request_Lobbies = "Request_Lobbies"
    Request_Game_History = "Request_Game_History"

    Message = "Message"
    Global_Chat_Message = "Global_Chat_Message"
    Lobby_Chat_Message = "Lobby_Chat_Message"

    Ping = "Ping"
    Disconnect = "Disconnect"
    Connect = "Connect"
    

    
    
