import asyncio
import logging
import time
from datetime import UTC, datetime, timedelta

from larpcam.domain import allowance
from larpcam.domain.allowance import Event, Kind
from larpcam.domain.exceptions import LarpError
from larpcam.domain.larps import build_prompt
from larpcam.domain.photo import clean_photo
from larpcam.domain.user import KEEP_DAYS, User
from larpcam.service_layer.ports import ImageRefused, Images, Storage, StorageDown, UnknownUser

log = logging.getLogger("uvicorn.error")


class NoConsent(LarpError):
    pass


class ImageFailed(LarpError):
    pass


async def sign_in(source: str, source_id: str, email: str, name: str, storage: Storage) -> int:
    """Return the user's id."""
    now = datetime.now(UTC)
    user = User(source, source_id, email, name)
    async with storage() as uow:
        await uow.users.add(user)
        await uow.events.add(Event(user.id, Kind.SIGN_IN, now))
        await uow.users.remove_inactive(now - timedelta(days=KEEP_DAYS))
        await uow.commit()
    return user.id


async def visit(user_id: int, storage: Storage) -> None:
    await _note(Event(user_id, Kind.VISIT, datetime.now(UTC)), storage)


async def sign_out(user_id: int, storage: Storage) -> None:
    try:
        await _note(Event(user_id, Kind.SIGN_OUT, datetime.now(UTC)), storage)
    except UnknownUser:
        pass


async def larps_left(user_id: int, storage: Storage) -> int:
    async with storage() as uow:
        history = await uow.events.list(user_id)
    return max(0, allowance.larps_left(history, datetime.now(UTC).date()))


async def make_larp(
    user_id: int, photo: bytes, larp_id: str, twist: str, consent: bool, total_daily: int, storage: Storage, images: Images
) -> bytes:
    """Return the finished JPEG."""
    if not consent:
        raise NoConsent
    prompt = build_prompt(larp_id, twist.strip())
    clean = await asyncio.to_thread(clean_photo, photo)
    if images.live:
        await _spend(user_id, larp_id, images.model, total_daily, storage)
    started = time.monotonic()

    async def finish(kind: Kind) -> None:
        seconds = round(time.monotonic() - started, 1)
        await _note(Event(user_id, kind, datetime.now(UTC), larp_id, images.live, images.model, seconds), storage)

    try:
        result = await images.edit(clean, prompt)
    except ImageRefused:
        await finish(Kind.REFUSED)
        raise
    except Exception as e:
        log.exception("image generation failed")
        await finish(Kind.FAILED)
        raise ImageFailed from e
    await finish(Kind.MADE)
    return result


async def _spend(user_id: int, larp_id: str, model: str, total_daily: int, storage: Storage) -> None:
    async with storage() as uow:
        # ponytail: one lock for everyone, so parallel requests can't overspend. Lock per user if this gets slow.
        await uow.lock()
        now = datetime.now(UTC)
        midnight = now.replace(hour=0, minute=0, second=0, microsecond=0)
        history = await uow.events.list(user_id)
        started_today = await uow.events.count_live_starts(midnight)
        await uow.events.add(
            allowance.start_larp(user_id, larp_id, model, history, started_today, total_daily, now)
        )
        await uow.commit()


async def _note(event: Event, storage: Storage) -> None:
    """If the database is down, the event is lost and the app carries on."""
    try:
        async with storage() as uow:
            await uow.events.add(event)
            await uow.commit()
    except StorageDown:
        log.error("event lost, database down: %s", event.kind)
