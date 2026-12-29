"""Changing an event drops what was cached of it, so the Gateway and sends see the change."""
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from app.caches import NotificationCoreCache
from app.repositories.event import EventRepository


class EventCacheTest(unittest.IsolatedAsyncioTestCase):

    async def asyncSetUp(self):
        self.cache, self.rows = {}, []

        async def set_key(key, value, expire=None):
            self.cache[key] = value

        async def get_key(key):
            return self.cache.get(key)

        async def delete(key):
            self.cache.pop(key, None)

        async def read(model, filters, **kwargs):
            return [row for row in self.rows if all(getattr(row, k) == v for k, v in filters.items())]

        async def write(row, model, values, where_clause):
            for found in await read(model, where_clause):
                found.__dict__.update(values)

        for target, replacement in (("set_key", set_key), ("get_key", get_key), ("delete", delete)):
            self.start(patch.object(NotificationCoreCache, target, replacement))
        self.start(patch("app.repositories.event.ORMWrapper.get_by_filters", read))
        self.start(patch("app.repositories.event.ORMWrapper.update_with_filters", write))
        self.start(patch.object(EventRepository, "_convert_event_to_dict",
                                AsyncMock(side_effect=lambda row: dict(row.__dict__))))
        self.start(patch("app.repositories.event.EventModel", lambda event: SimpleNamespace(**event)))
        self.start(patch("app.repositories.event.EventRepository.get_events_by_id",
                         AsyncMock(side_effect=lambda id: next(r for r in self.rows if r.id == id))))

    def start(self, patcher):
        patcher.start()
        self.addCleanup(patcher.stop)

    async def create(self, id, name):
        async def add(model, details):
            self.rows.append(SimpleNamespace(**details))
            return self.rows[-1]

        with patch("app.repositories.event.ORMWrapper.create", add):
            await EventRepository.create_event({"id": id, "app_name": "shop", "event_name": name, "actions": 1})

    async def test_reads_follow_writes(self):
        await self.create(1, "placed")
        self.assertEqual([e.event_name for e in await EventRepository.get_events()], ["placed"])
        self.assertEqual((await EventRepository.get_event("shop", "placed")).actions, 1)
        self.assertEqual(len(self.cache), 2)

        await self.create(2, "shipped")
        self.assertEqual(len(await EventRepository.get_events()), 2)

        await EventRepository.update_event("shop", "placed", {"actions": 2})
        self.assertEqual((await EventRepository.get_event("shop", "placed")).actions, 2)

        await EventRepository.update_event_with_id(1, {"actions": 3})
        self.assertEqual((await EventRepository.get_event("shop", "placed")).actions, 3)
        self.assertEqual((await EventRepository.get_events())[0].actions, 3)

    async def test_a_failed_cache_delete_does_not_fail_the_write(self):
        with patch.object(NotificationCoreCache, "delete", AsyncMock(side_effect=OSError("down"))):
            await self.create(1, "placed")
        self.assertEqual(len(self.rows), 1)
