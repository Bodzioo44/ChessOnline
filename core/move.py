from dataclasses import dataclass
from typing import Optional, Type

@dataclass(frozen=True)
class Move:
    start_pos: tuple[int, int]
    end_pos: tuple[int, int]
    promotion: Optional[Type] = None