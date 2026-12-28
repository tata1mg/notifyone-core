"""What each channel service sends on, and the status it records."""
import json
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from app.framework.settings import CONFIG

from app.constants import EventPriority
from app.services.email import EmailHandler
from app.services.logging import NotificationRequestLog
from app.services.push import PushHandler
from app.services.sms import SMSHandler
from app.services.whatsapp import WhatsappHandler
from app.utilities.drivers import CustomJinjaEnvironment

EVENT = SimpleNamespace(id=1, event_name="order", app_name="shop", priority=EventPriority.HIGH)
LOG_ROW = SimpleNamespace(id=7)


def request(**to):
    return {
        "request_id": "r1",
        "to": to,
        "body": {"name": "Asha"},
        "channels": {"email": {}, "whatsapp": {"body_values": ["A1"]}},
        "attachments": [],
    }


def returns(target, value):
    return patch(target, AsyncMock(return_value=value))


class ChannelHandlerTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        # The server does this on start.
        await CustomJinjaEnvironment.set_jinja_env()

    async def handle(self, handler, body):
        dispatcher = SimpleNamespace(publish=AsyncMock(return_value="published"))
        record = AsyncMock()
        with patch.object(handler, "_dispatch_notification", dispatcher), \
                patch.object(NotificationRequestLog, "update_notification_request_processed_status", record):
            result = await handler.handle(EVENT, body, LOG_ROW)
        return result, dispatcher.publish, record.await_args.kwargs

    def sms_template(self, content="Hi {{ name }}"):
        return returns("app.services.sms.SmsContentRepository.get_sms_content_from_event_id",
                       SimpleNamespace(content=content))

    async def test_sms_renders_the_template(self):
        with self.sms_template():
            result, publish, recorded = await self.handle(SMSHandler, request(mobile=["99", "88"]))
        payload = publish.await_args.kwargs["payload"]
        self.assertEqual(result, "published")
        self.assertEqual((payload["to"], payload["message"], payload["notification_log_id"]),
                         ("99", "Hi Asha", 7))
        self.assertEqual(publish.await_args.kwargs["priority"], EventPriority.HIGH)
        self.assertEqual(recorded["status"], "INITIATED")

    async def test_missing_address_is_not_eligible(self):
        for handler in (SMSHandler, WhatsappHandler, EmailHandler):
            result, publish, recorded = await self.handle(handler, request())
            publish.assert_not_awaited()
            self.assertFalse(result.is_success)
            self.assertEqual(recorded["status"], "NOT_ELIGIBLE")

    async def test_test_environment_blocks_unlisted_numbers(self):
        with patch.dict(CONFIG, {"TEST_ENVIRONMENT": True, "TEST_ALLOWED_MOBILES": ["11"]}):
            _, publish, recorded = await self.handle(SMSHandler, request(mobile=["99"]))
        publish.assert_not_awaited()
        self.assertEqual(recorded["status"], "NOT_ELIGIBLE")

    async def test_template_error_is_failed(self):
        with self.sms_template("{% if %}"):
            result, publish, recorded = await self.handle(SMSHandler, request(mobile=["99"]))
        publish.assert_not_awaited()
        self.assertTrue(result.unhandled_exception)
        self.assertEqual(recorded["status"], "FAILED")

    async def test_push_sends_every_device(self):
        detail = SimpleNamespace(title="Hi {{ name }}", body="b", target="t", image="")
        with returns("app.services.push.PushNotificationRepository.get_push_notification", detail):
            _, publish, recorded = await self.handle(PushHandler, request(device=["d1", "d2"]))
        push_data = publish.await_args.kwargs["payload"]["push_data"]
        self.assertEqual(push_data["title"], "Hi Asha")
        self.assertEqual(push_data["registered_devices"], [{"register_id": "d1"}, {"register_id": "d2"}])
        self.assertEqual(json.loads(recorded["content"]), push_data)

    async def test_push_without_a_template_is_not_eligible(self):
        with returns("app.services.push.PushNotificationRepository.get_push_notification", None):
            _, publish, recorded = await self.handle(PushHandler, request(device=["d1"]))
        publish.assert_not_awaited()
        self.assertEqual(recorded["status"], "NOT_ELIGIBLE")

    async def test_whatsapp_payload(self):
        with returns("app.services.whatsapp.WhatsappContentRepository.get_whatsapp_content_from_event_id",
                     SimpleNamespace(name="order_tpl")):
            _, publish, _ = await self.handle(WhatsappHandler, request(mobile=["99"]))
        payload = publish.await_args.kwargs["payload"]
        self.assertEqual((payload["mobile"], payload["template"], payload["body_values"]),
                         ("99", "order_tpl", ["A1"]))

    async def test_email_uses_app_sender_defaults(self):
        app = SimpleNamespace(email=SimpleNamespace(
            reply_to="r@example.com",
            sender=SimpleNamespace(name="Shop", address="s@example.com")))
        content = SimpleNamespace(id=1, content="<p>Hi {{ name }}</p>", subject="For {{ name }}")
        with returns("app.services.email.AppsRepository.get_app_by_name", app), \
                returns("app.services.email.EmailContentRepository.get_email_content_from_event_id", content), \
                patch.object(EmailHandler, "is_content_html", return_value=True):
            _, publish, _ = await self.handle(EmailHandler, request(email=["a@example.com"]))
        payload = publish.await_args.kwargs["payload"]
        self.assertEqual((payload["subject"], payload["to"]), ("For Asha", "a@example.com"))
        self.assertIn("Hi Asha", payload["message"])
        self.assertEqual(payload["sender"],
                         {"reply_to": "r@example.com", "name": "Shop", "address": "s@example.com"})

    async def test_email_for_unknown_app_is_not_eligible(self):
        with returns("app.services.email.AppsRepository.get_app_by_name", None):
            _, publish, recorded = await self.handle(EmailHandler, request(email=["a@example.com"]))
        publish.assert_not_awaited()
        self.assertEqual(recorded["status"], "NOT_ELIGIBLE")


if __name__ == "__main__":
    unittest.main()
