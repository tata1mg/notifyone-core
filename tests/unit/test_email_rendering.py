"""Email templates are written to disk and rendered from there. No templates ship with the code."""
import os
import unittest

from app.services.email import EmailHandler
from app.utilities.drivers import CustomJinjaEnvironment


class EmailRenderingTest(unittest.IsolatedAsyncioTestCase):

    async def asyncSetUp(self):
        await CustomJinjaEnvironment.set_jinja_env()

    async def test_jade_content_renders_for_send_and_preview(self):
        for request_type in (None, "preview"):
            with self.subTest(request_type=request_type):
                html = await EmailHandler.get_html_from_content(
                    "p Hello #{name}", {}, {"name": "Asha"}, 999001, request_type, "test")
                self.assertIn("Hello Asha", html)
        written = os.path.join(EmailHandler.get_db_files_path()[0], "999001.jade")
        self.addCleanup(os.remove, written)
