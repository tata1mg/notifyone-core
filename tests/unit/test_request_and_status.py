"""Channel selection, retries, trigger limits and status updates."""
import asyncio
import json
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from app.services.logging import NotificationRequestLog
from app.services.notification_request import NotificationRequest
from app.services.status_updates import NotificationStatusUpdate

MODULE = "app.services.notification_request"


class Event:
    event_name = "order"

    def __init__(self, channels, limits=None):
        self.channels = list(channels)
        self.triggers_limit = limits or {}

    def get_active_channels(self):
        return list(self.channels)

    def mute_channels(self, muted):
        self.channels = [c for c in self.channels if c not in muted]

    def is_trigger_limit_enabled_for_any_active_channel(self):
        return bool(self.triggers_limit)

    def is_trigger_limit_enabled_for_channel(self, channel):
        return channel in self.triggers_limit


class NotificationRequestTest(unittest.IsolatedAsyncioTestCase):
    async def run_request(self, event, receive_count=1, triggered=(), counts=None):
        sent = []

        def handler(channel):
            async def handle(*args):
                sent.append(channel)
                return SimpleNamespace(unhandled_exception=False)
            return SimpleNamespace(handle=handle)

        logs = {c: SimpleNamespace(id=c) for c in event.channels}
        body = {"app_name": "shop", "event_name": "order", "request_id": "r1", "source_identifier": "u1"}
        with patch(f"{MODULE}.EventRepository.get_event", AsyncMock(return_value=event)), \
                patch(f"{MODULE}.SMSHandler", handler("sms")), \
                patch(f"{MODULE}.EmailHandler", handler("email")), \
                patch(f"{MODULE}.PushHandler", handler("push")), \
                patch(f"{MODULE}.WhatsappHandler", handler("whatsapp")), \
                patch.object(NotificationRequestLog, "log_notification_request", AsyncMock(return_value=logs)), \
                patch.object(NotificationRequestLog, "get_already_triggered_channels",
                             AsyncMock(return_value=list(triggered))), \
                patch.object(NotificationRequestLog, "get_triggered_count_for_limit_check",
                             AsyncMock(return_value=counts)), \
                patch.object(NotificationRequestLog, "update_notification_log", AsyncMock()) as barred:
            ok = await NotificationRequest.handle_notification_request_async(
                json.dumps(body), "sub", receive_count)
            await asyncio.sleep(0)
        return ok, sorted(sent), barred

    async def test_every_active_channel_is_handled(self):
        ok, sent, _ = await self.run_request(Event(["sms", "email", "push", "whatsapp"]))
        self.assertTrue(ok)
        self.assertEqual(sent, ["email", "push", "sms", "whatsapp"])

    async def test_retry_skips_channels_already_triggered(self):
        _, sent, _ = await self.run_request(Event(["sms", "email"]), receive_count=2, triggered=["sms"])
        self.assertEqual(sent, ["email"])

    async def test_channel_over_its_trigger_limit_is_dropped(self):
        event = Event(["sms", "email"], limits={"sms": 1, "email": 5})
        _, sent, barred = await self.run_request(event, counts={"sms": 2, "email": 2})
        self.assertEqual(sent, ["email"])
        self.assertEqual(barred.await_args.kwargs["status"], "FAILED")


class StatusUpdateTest(unittest.IsolatedAsyncioTestCase):
    async def update(self, payload):
        with patch.object(NotificationRequestLog, "update_notification_log", AsyncMock()) as log, \
                patch.object(NotificationRequestLog, "upsert_attempt_log", AsyncMock()) as attempt:
            done = await NotificationStatusUpdate.handle_status_update(payload, "sub")
        self.assertTrue(done)
        return log, attempt

    async def test_valid_update_is_recorded(self):
        log, attempt = await self.update(json.dumps(
            {"notification_log_id": 7, "status": "SUCCESS", "operator": "P", "attempt_number": 1}))
        self.assertEqual(log.await_args.args, (7,))
        self.assertEqual(log.await_args.kwargs["operator"], "P")
        self.assertEqual(attempt.await_args.kwargs["attempt_number"], 1)

    async def test_bad_updates_are_dropped(self):
        for payload in ("not json", "{}", json.dumps({"notification_log_id": 7, "status": "NEW"})):
            log, attempt = await self.update(payload)
            log.assert_not_awaited()
            attempt.assert_not_awaited()


if __name__ == "__main__":
    unittest.main()
