from dataclasses import dataclass

KEEP_DAYS = 90


@dataclass
class User:
    source: str
    source_id: str
    email: str
    name: str
    id: int | None = None
