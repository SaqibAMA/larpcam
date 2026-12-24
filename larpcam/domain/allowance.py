from dataclasses import dataclass
from datetime import UTC, date, datetime
from enum import StrEnum

from larpcam.domain.exceptions import EveryoneOutOfLarps, OutOfLarps

FIRST_DAY_LARPS = 10
RETURN_DAY_LARPS = 3


class Kind(StrEnum):
    SIGN_IN = "sign_in"
    SIGN_OUT = "sign_out"
    VISIT = "visit"
    STARTED = "larp_started"
    MADE = "larp_made"
    REFUSED = "larp_refused"
    FAILED = "larp_failed"


@dataclass(frozen=True)
class Event:
    user_id: int
    kind: Kind
    at: datetime
    larp: str | None = None
    live: bool | None = None
    model: str | None = None
    seconds: float | None = None


def larps_left(history: list[Event], today: date) -> int:
    """Days are UTC. Failed larps are handed back, refused ones are not."""
    earlier_days = {e.at.astimezone(UTC).date() for e in history} - {today}
    live = [e.kind for e in history if e.live]
    used = live.count(Kind.STARTED) - live.count(Kind.FAILED)
    return FIRST_DAY_LARPS + RETURN_DAY_LARPS * len(earlier_days) - used


def start_larp(
    user_id: int, larp_id: str, model: str, history: list[Event], started_today: int, total_daily: int, now: datetime
) -> Event:
    if started_today >= total_daily:
        raise EveryoneOutOfLarps
    if larps_left(history, now.date()) <= 0:
        raise OutOfLarps
    return Event(user_id, Kind.STARTED, now, larp_id, True, model)
