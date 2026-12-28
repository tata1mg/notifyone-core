"""Email bodies render from stored content: MJML or HTML, with Jinja and named includes."""
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from app.manager.email_manager import EmailManager
from app.services.email import EmailHandler
from app.utilities.drivers import CustomJinjaEnvironment

MJML = "<mjml><mj-body><mj-section><mj-column>%s</mj-column></mj-section></mj-body></mjml>"


def template(id, name, content, event_id=None):
    return SimpleNamespace(id=id, name=name, content=content, event_id=event_id)


class EmailRenderingTest(unittest.IsolatedAsyncioTestCase):

    async def asyncSetUp(self):
        await CustomJinjaEnvironment.set_jinja_env()

    async def test_mjml_is_compiled_after_jinja(self):
        content = MJML % "{% for item in items %}<mj-text>{{ item }}</mj-text>{% endfor %}"
        html = await EmailHandler.render(content, {"items": ["Tea", "Salt & <Pepper>"]}, {})
        self.assertTrue(html.lstrip().lower().startswith("<!doctype html>"))
        self.assertIn("Tea", html)
        self.assertIn("Salt &amp; &lt;Pepper&gt;", html)
        self.assertNotIn("<mj-", html)

    async def test_html_values_are_not_escaped(self):
        html = await EmailHandler.render("<html><body>{{ block }}</body></html>", {"block": "<b>x</b>"}, {})
        self.assertEqual(html, "<html><body><b>x</b></body></html>")

    async def test_includes_by_name_nested(self):
        includes = {"footer": '<mj-text>Bye {{ name }}</mj-text>{% include "legal" %}',
                    "legal": "<mj-text>Terms</mj-text>"}
        html = await EmailHandler.render(MJML % '{% include "footer" %}', {"name": "Asha"}, includes)
        self.assertIn("Bye Asha", html)
        self.assertIn("Terms", html)

    async def test_errors_are_described(self):
        cases = [('{% include "nope" %}', {}, 'no include named "nope"'),
                 ('{% include "a" %}', {"a": '{% include "a" %}'}, "includes itself"),
                 ("<html>\n{% if %}</html>", {}, "Line 2"),
                 ("<html>{{ ''.__class__.__mro__ }}</html>", {}, "unsafe"),
                 ("<mjml><mj-body>", {}, "MjmlError"),
                 ('<mjml><mj-body><mj-include path="/etc/hosts" /></mj-body></mjml>', {}, "unable to load"),
                 ("doctype html\nhtml\n  p Hi", {}, "Jade"),
                 ("div\n  $include_start-4-$include_end", {}, "Jade")]
        for content, includes, expected in cases:
            with self.subTest(expected=expected):
                with self.assertRaises(Exception) as raised:
                    await EmailHandler.render(content, {"a": 1}, includes)
                self.assertIn(expected, CustomJinjaEnvironment.describe_error(raised.exception))

    async def test_dependent_events_follow_nested_includes(self):
        rows = [template(1, "legal", "Terms"),
                template(2, "footer", '{% include "legal" %}'),
                template(3, "order_shop", '{% include "footer" %}', event_id=7),
                template(4, "other_shop", "the word legal, not included", event_id=8)]

        async def search(content, size):
            return [row for row in rows if content in row.content]

        with patch("app.services.email.EmailContentRepository.search_emails", search):
            self.assertEqual(await EmailHandler.get_all_dependent_events("legal"), [3])

    async def test_includes_listed_for_a_template(self):
        find = AsyncMock(side_effect=lambda name: template(2, name, "x") if name == "footer" else None)
        with patch("app.manager.email_manager.EmailContentRepository.get_email_content_from_name", find):
            includes = await EmailManager.get_includes_in_template(
                '<html>{% include "footer" %}{% include "gone" %}</html>')
        self.assertEqual(includes, [{"id": 2, "name": "footer"}])
