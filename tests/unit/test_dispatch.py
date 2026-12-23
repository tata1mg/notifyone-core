"""Critical requests go to the Handler over HTTP, the rest go to the queue."""
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from app.constants import EventPriority, NotificationRequestLogStatus
from app.services.email import EmailHandler
from app.services.push import PushHandler
from app.services.sms import SMSHandler
from app.services.whatsapp import WhatsappHandler
from app.utilities.http import RestApiClientWrapper

CONFIG = {
    "SYNC_CHANNEL": {"HOST": "http://handler:9403"},
    "ASYNC_CHANNEL": {"QUEUE_NAME": "queue"},
}


class PriorityDispatchTest(unittest.IsolatedAsyncioTestCase):
    def setup_channel(self, handler):
        config = {key: dict(value) for key, value in CONFIG.items()}
        with patch("app.services.abstract_handler.SQSWrapper") as sqs, \
                patch.object(handler, "_channel_config", config), \
                patch.object(handler, "_dispatch_notification", None):
            sqs.return_value.publish = AsyncMock(return_value="queued")
            handler.setup()
            return handler._dispatch_notification

    async def test_each_channel_has_its_own_handler_route(self):
        for handler, channel in ((EmailHandler, "email"), (SMSHandler, "sms"),
                                 (PushHandler, "push"), (WhatsappHandler, "whatsapp")):
            dispatcher = self.setup_channel(handler)
            self.assertEqual(dispatcher.sync_dispatcher._endpoint, f"/{channel}/notify")

    async def test_priority_picks_the_dispatcher(self):
        dispatcher = self.setup_channel(SMSHandler)
        dispatcher.sync_dispatcher.publish = AsyncMock(return_value="sent")

        self.assertEqual(await dispatcher.publish({}, EventPriority.CRITICAL), "sent")
        for priority in (EventPriority.HIGH, EventPriority.MEDIUM, EventPriority.LOW):
            self.assertEqual(await dispatcher.publish({}, priority), "queued")


class SyncPublishTest(unittest.IsolatedAsyncioTestCase):
    async def publish(self, status, data):
        reply = AsyncMock(return_value=SimpleNamespace(status=status, data=data))
        with patch("app.utilities.http.rest.BaseHttpRequest.request", reply):
            client = RestApiClientWrapper("http://handler:9403", "/sms/notify", "POST")
            result = await client.publish({"to": "99"})
        self.assertEqual(reply.await_args.args, ("POST", "http://handler:9403/sms/notify"))
        return result

    async def test_success_keeps_operator_details(self):
        result = await self.publish(200, {"operator": {"name": "P", "event_id": "1"}})
        self.assertTrue(result.is_success)
        self.assertEqual((result.operator_details.name, result.operator_details.event_id), ("P", "1"))

    async def test_error_reply_is_failed(self):
        result = await self.publish(500, {"error": {"message": "boom"}})
        self.assertFalse(result.is_success)
        self.assertEqual((result.status, result.message), (NotificationRequestLogStatus.FAILED, "boom"))


if __name__ == "__main__":
    unittest.main()
