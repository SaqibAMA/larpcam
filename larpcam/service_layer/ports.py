from contextlib import AbstractAsyncContextManager
from datetime import datetime
from typing import Protocol

from larpcam.domain.allowance import Event
from larpcam.domain.exceptions import LarpError
from larpcam.domain.user import User


class StorageDown(LarpError):
    pass


class UnknownUser(LarpError):
    pass


class ImageRefused(LarpError):
    """The provider refused the photo or prompt on content grounds."""


class Users(Protocol):
    async def add(self, user: User) -> None:
        """Set user.id. A user with the same source and source_id is replaced and keeps their id."""

    async def remove_inactive(self, since: datetime) -> None:
        """Permanently delete users with no events after `since`, and their events."""


class Events(Protocol):
    async def add(self, event: Event) -> None:
        """Raises UnknownUser if the user has been deleted."""

    async def list(self, user_id: int) -> list[Event]: ...

    async def count_live_starts(self, since: datetime) -> int: ...


class UnitOfWork(Protocol):
    """Anything not committed is rolled back on exit."""

    users: Users
    events: Events

    async def lock(self) -> None:
        """Wait until no other unit of work holds the lock. Released on exit."""

    async def commit(self) -> None: ...


class Storage(Protocol):
    def __call__(self) -> AbstractAsyncContextManager[UnitOfWork]:
        """Entering, or any call inside, raises StorageDown if the database can't be reached."""


class Images(Protocol):
    live: bool
    model: str | None

    async def edit(self, photo: bytes, prompt: str) -> bytes:
        """Return a JPEG. Raises ImageRefused on a content refusal."""
