"""The Slack channel: templates, sending and events."""
import json
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from app.constants import NotificationChannels, Providers
from app.framework.exceptions import BadRequestException
from app.manager.slack_manager import SlackManager
from app.services import slack as service
from app.services.dashboard.providers import DashboardProvidersScreen as Screen
from app.utilities.drivers import CustomJinjaEnvironment
from app.utilities.slack import render_slack_message
from app.utilities.utils import get_default_actions, get_default_trigger_limits


class SlackTemplateTest(unittest.IsolatedAsyncioTestCase):

    async def asyncSetUp(self):
        await CustomJinjaEnvironment.set_jinja_env()

    async def test_text(self):
        self.assertEqual(await render_slack_message("Order {{ id }} paid", {"id": 7}), "Order 7 paid")

    async def test_data_cannot_break_a_json_template(self):
        template = json.dumps({"text": "t", "blocks": [{"type": "section", "text": {"type": "mrkdwn",
                                                                                   "text": "Hi {{ name }}"}}]})
        message = json.loads(await render_slack_message(template, {"name": 'A "quoted"\nname'}))
        self.assertEqual(message["blocks"][0]["text"]["text"], 'Hi A "quoted"\nname')

    async def test_a_template_with_logic_must_still_give_json(self):
        with self.assertRaises(BadRequestException):
            await SlackManager.get_slack_template_previews('{"text": {{ name }} }', {"name": "a b"})


class SlackSendTest(unittest.IsolatedAsyncioTestCase):

    async def send(self, to, dispatcher):
        await CustomJinjaEnvironment.set_jinja_env()
        event = SimpleNamespace(id=1, event_name="order", app_name="shop", priority="high")
        with patch.object(service.SlackHandler, "_dispatch_notification", dispatcher), \
                patch.object(service.SlackContentRepository, "get_slack_content_from_event_id",
                             AsyncMock(return_value=SimpleNamespace(content="Hi {{ n }}"))), \
                patch.object(service.NotificationRequestLog, "update_notification_request_processed_status",
                             AsyncMock()) as log:
            await service.SlackHandler.handle(event, {"to": to, "body": {"n": "A"}, "request_id": "r"},
                                              SimpleNamespace(id=5))
        return log.await_args.kwargs

    async def test_the_message_goes_to_the_first_recipient(self):
        dispatcher = SimpleNamespace(publish=AsyncMock())
        await self.send({"slack": ["#orders", "#other"]}, dispatcher)
        payload = dispatcher.publish.await_args.kwargs["payload"]
        self.assertEqual((payload["to"], payload["message"]), ("#orders", "Hi A"))

    async def test_no_recipient_or_no_setup_is_logged(self):
        self.assertEqual((await self.send({}, None))["status"], "NOT_ELIGIBLE")
        self.assertIn("not set up", (await self.send({"slack": ["#a"]}, None))["message"])


class SlackSetupTest(unittest.IsolatedAsyncioTestCase):

    def test_new_events_have_the_channel(self):
        self.assertEqual(get_default_actions()["slack"], 0)
        self.assertEqual(get_default_trigger_limits()["slack"], 1)

    async def test_events_without_a_slack_limit_can_be_listed(self):
        row = {"id": 1, "content": "x", "actions": '{"slack": 1}', "triggers_limit": '{"sms": 1}'}
        self.assertEqual((await SlackManager._filter_slack_template(row))["triggers_limit"], 1)

    def test_the_token_is_required(self):
        with self.assertRaises(BadRequestException):
            Screen._complete_configuration({"SLACK_BOT_TOKEN": ""}, Providers.SLACK.value)
        kept = Screen._complete_configuration({"SLACK_BOT_TOKEN": ""}, Providers.SLACK.value,
                                              {"SLACK_BOT_TOKEN": "old"})
        self.assertEqual(kept["SLACK_BOT_TOKEN"], "old")

    def test_the_recipient_field(self):
        self.assertEqual(NotificationChannels.get_sent_to_for_channel("slack", {"to": {}}), [])
