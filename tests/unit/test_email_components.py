"""Shared components: listed with the emails that use them, checked on save, not deleted while used."""
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from app.framework.exceptions import BadRequestException
from app.manager.email_manager import EmailManager
from app.utilities.drivers import CustomJinjaEnvironment

REPOSITORY = "app.manager.email_manager.EmailContentRepository."


def template(id, name, content, event_id=None):
    return SimpleNamespace(id=id, name=name, content=content, event_id=event_id,
                           subject="Hi {{ name }}", description="")


class EmailComponentTest(unittest.IsolatedAsyncioTestCase):

    async def asyncSetUp(self):
        await CustomJinjaEnvironment.set_jinja_env()
        self.rows = {row.id: row for row in [
            template(1, "footer", "<p>Bye</p>"),
            template(2, "unused", "<p>x</p>"),
            template(3, "order_shop", '<html>{% include "footer" %}</html>', event_id=7),
            template(4, "old_shop", '<html>{% include "footer" %}</html>', event_id=8)]}
        events = {7: SimpleNamespace(app_name="shop", event_name="order", is_deleted=False),
                  8: SimpleNamespace(app_name="shop", event_name="old", is_deleted=True)}

        async def by_id(id):
            return self.rows[int(id)]

        async def search(content, size):
            return [row for row in self.rows.values() if content in row.content]

        components = AsyncMock(side_effect=lambda: [r for r in self.rows.values() if not r.event_id])
        self.deleted = AsyncMock()
        self.cached = AsyncMock()
        self.sample = AsyncMock(return_value={"name": "Asha"})
        for target, replacement in (
                (REPOSITORY + "get_email_content_from_template_id", by_id),
                (REPOSITORY + "get_all_non_event_email_content", components),
                (REPOSITORY + "delete_email_content", self.deleted),
                (REPOSITORY + "name_exists", AsyncMock(side_effect=lambda name: name == "footer")),
                ("app.services.email.EmailContentRepository.search_emails", search),
                ("app.services.email.EmailContentRepository.get_all_non_event_email_content", components),
                ("app.manager.email_manager.EventRepository.get_events_by_id",
                 AsyncMock(side_effect=lambda id: events[id])),
                ("app.manager.email_manager.GenericDataStoreManager.get_event_body", self.sample),
                ("app.manager.email_manager.CacheHelper.create_preview_cache", self.cached)):
            patcher = patch(target, replacement)
            patcher.start()
            self.addCleanup(patcher.stop)

    async def preview(self, id, content):
        return (await EmailManager.get_email_template_previews("s", content, id, "me"))["previews"]

    async def test_list_names_the_emails_that_are_not_deleted(self):
        listed = (await EmailManager.get_components())["components"]
        self.assertEqual([(c["name"], c["used_by"]) for c in listed],
                         [("footer", [{"app_name": "shop", "event_name": "order"}]), ("unused", [])])

    async def test_preview_renders_each_email_with_the_new_content(self):
        previews = await self.preview(1, "<p>Later {{ name }}</p>")
        self.assertEqual(previews, [{"app_name": "shop", "event_name": "order",
                                     "content": "<html><p>Later Asha</p></html>", "subject": "Hi Asha"}])

    async def test_an_email_without_sample_data_does_not_block_saving(self):
        self.sample.return_value = None
        self.assertIn("sample data", (await self.preview(1, "<p>x</p>"))[0]["error"])
        self.cached.assert_awaited_with("me", 1, [3])

    async def test_an_unused_component_can_be_previewed_and_saved(self):
        self.assertEqual(await self.preview(2, "<p>new</p>"), [])
        self.cached.assert_awaited_with("me", 2, [2])

    async def test_errors(self):
        with self.assertRaises(BadRequestException) as broken:
            await self.preview(2, "{% if %}")
        self.assertIn("Line 1", broken.exception.error)
        with self.assertRaises(BadRequestException) as failing:
            await self.preview(1, "{{ name.first.second }}")
        self.assertIn("shop/order", failing.exception.error)
        for name, expected in (("has space", "letters"), ("footer", "already taken")):
            with self.assertRaises(BadRequestException) as raised:
                await EmailManager.include_email_template(name, "x", None, None, "me")
            self.assertIn(expected, raised.exception.error)

    async def test_delete_only_when_unused(self):
        with self.assertRaises(BadRequestException) as used:
            await EmailManager.delete_component(1)
        self.assertIn("order_shop", used.exception.error)
        self.deleted.assert_not_awaited()
        await EmailManager.delete_component(2)
        self.deleted.assert_awaited_once_with(2)
