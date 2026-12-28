"""Server setup, logging and AWS clients."""
import json
import subprocess
import sys
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

from app.framework import aws, server

# Runs in its own process, as logging set up here would outlive the test.
LOG_SCRIPT = """
import logging
from types import SimpleNamespace
from sanic import Sanic
from app.framework.errors import JSONErrorHandler
from app.framework.exceptions import BadRequestException
from app.framework.logs import use_json_logs

Sanic("logs")
use_json_logs("core")
logging.getLogger("sanic.root").info("from sanic")
logging.getLogger("sanic.error").error("sanic error")
logging.getLogger().info("not written")
logging.getLogger().warning("from the app")
logging.getLogger("access").info("request")
JSONErrorHandler().default(SimpleNamespace(path="/x"), BadRequestException("no"))
"""


class LogSetupTest(unittest.TestCase):

    def test_each_line_is_written_once(self):
        result = subprocess.run([sys.executable, "-W", "ignore", "-c", LOG_SCRIPT],
                                capture_output=True, text=True, check=True)
        lines = [json.loads(line) for line in (result.stdout + result.stderr).splitlines()]
        self.assertEqual(sorted(line["message"] for line in lines),
                         ["Handled exception BadRequestException for /x",
                          "from sanic", "from the app", "request", "sanic error"])


class APMTest(unittest.TestCase):

    def apm_is_started(self, config):
        with patch.object(server, "Client"), patch.object(server, "ElasticAPM") as elastic_apm:
            server.create_app(dict(config, NAME="apm_%s" % id(config)), [], [])
        return elastic_apm.called

    def test_on_unless_the_config_turns_it_off(self):
        self.assertTrue(self.apm_is_started({"APM": {"ENABLED": True}}))
        self.assertTrue(self.apm_is_started({"APM": {"SERVER_URL": "http://apm"}}))
        self.assertFalse(self.apm_is_started({"APM": {"ENABLED": False}}))
        self.assertFalse(self.apm_is_started({}))


class AWSClientTest(unittest.IsolatedAsyncioTestCase):

    async def test_settings_are_read_by_service_prefix(self):
        session = MagicMock()
        session.create_client.return_value.__aenter__ = AsyncMock(return_value="client")
        with patch.object(aws, "get_session", return_value=session):
            client = await aws.create_client("sns", {"SNS_REGION": "eu-west-2", "SNS_ENDPOINT_URL": ""})
        self.assertEqual(client, "client")
        options = session.create_client.call_args.kwargs
        self.assertEqual((options["region_name"], options["endpoint_url"]), ("eu-west-2", None))


if __name__ == "__main__":
    unittest.main()
