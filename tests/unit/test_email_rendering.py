"""Stored email templates render with no templates shipped with the code."""
import os
import unittest
from unittest.mock import patch

from jinja2 import DictLoader

from app.services.email import EmailHandler
from app.utilities.drivers import CustomJinjaEnvironment


class EmailRenderingTest(unittest.IsolatedAsyncioTestCase):

    async def test_jade_content_renders_for_send_and_preview(self):
        await CustomJinjaEnvironment.set_jinja_env()
        # Held in memory: coverage cannot report on a template file that a test wrote and removed.
        written = {}

        async def write(path, content):
            written[os.path.relpath(path, EmailHandler.get_templates_path())] = content

        with patch("app.services.email.write_file_async", write), \
                patch.object(CustomJinjaEnvironment.jinja_environment, "loader", DictLoader(written)), \
                patch("app.services.email.utils.delete_file"):
            for request_type in (None, "preview"):
                with self.subTest(request_type=request_type):
                    html = await EmailHandler.get_html_from_content(
                        "p Hello #{name}", {}, {"name": "Asha"}, 999001, request_type, "test")
                    self.assertIn("Hello Asha", html)
        self.assertEqual(sorted(written), ["db_files/999001.jade", "preview/test-999001.jade"])
