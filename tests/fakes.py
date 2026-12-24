import io
from contextlib import asynccontextmanager
from dataclasses import replace
from datetime import timedelta

from PIL import Image

from larpcam.domain.allowance import Kind
from larpcam.service_layer.ports import StorageDown, UnknownUser


def photo(size=(600, 400), **save):
    out = io.BytesIO()
    Image.new("RGB", size, "teal").save(out, "JPEG", **save)
    return out.getvalue()


class FakeUsers:
    def __init__(self, rows):
        self.rows = rows

    async def add(self, user):
        known = self.rows.get((user.source, user.source_id))
        user.id = known.id if known else len(self.rows) + 1
        self.rows[user.source, user.source_id] = user

    async def remove_inactive(self, since):
        self.removed_since = since


class FakeEvents:
    def __init__(self, rows, users):
        self.rows, self.users = rows, users

    async def add(self, event):
        if event.user_id not in [u.id for u in self.users.values()]:
            raise UnknownUser
        self.rows.append(event)

    async def list(self, user_id):
        return [e for e in self.rows if e.user_id == user_id]

    async def count_live_starts(self, since):
        return sum(e.kind == Kind.STARTED and bool(e.live) and e.at >= since for e in self.rows)


class FakeUnitOfWork:
    def __init__(self, storage):
        self.storage = storage
        self.user_rows, self.event_rows = dict(storage.users), list(storage.events)
        self.users = FakeUsers(self.user_rows)
        self.events = FakeEvents(self.event_rows, self.user_rows)

    async def lock(self):
        self.storage.locks += 1

    async def commit(self):
        self.storage.users, self.storage.events = self.user_rows, self.event_rows


class FakeStorage:
    def __init__(self):
        self.users, self.events, self.locks, self.down = {}, [], 0, False

    @asynccontextmanager
    async def __call__(self):
        if self.down:
            raise StorageDown
        yield FakeUnitOfWork(self)

    @property
    def kinds(self):
        return [e.kind.value for e in self.events]

    def next_day(self):
        self.events = [replace(e, at=e.at - timedelta(days=1)) for e in self.events]


class FakeImages:
    def __init__(self, live=True):
        self.live, self.model = live, "fake-model" if live else None
        self.sent, self.error = [], None

    async def edit(self, image, prompt):
        self.sent.append((image, prompt))
        if self.error:
            raise self.error
        return photo()
