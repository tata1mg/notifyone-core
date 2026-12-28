"""What Core used to get from shared libraries: errors, requests, models, the cache and queues."""
import datetime
import json
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from sanic.exceptions import NotFound
from tortoise import exceptions as orm

from app.caches import redis_cache
from app.exceptions import ForbiddenException, ResourceNotFoundException
from app.framework.errors import JSONErrorHandler
from app.framework.exceptions import BadRequestException, HTTPRequestException, JsonDecodeException
from app.framework.request import json_body, query_params
from app.framework.sqs import SQSQueue
from app.models.fields import NaiveDatetimeField
from app.models.notification_core_db import ProvidersDBModel


class ErrorsTest(unittest.TestCase):

    def answer(self, exception):
        capture = MagicMock()
        with patch("app.framework.errors.logger"):
            response = JSONErrorHandler(capture).default(SimpleNamespace(path="/x"), exception)
        return response.status, json.loads(response.body)["error"]["message"], capture.called

    def test_what_the_caller_did_is_answered_and_not_reported(self):
        self.assertEqual(self.answer(BadRequestException("no")), (400, "no", False))
        self.assertEqual(self.answer(ForbiddenException("not yours")), (401, "not yours", False))  # 403 is reported as 401
        self.assertEqual(self.answer(orm.IntegrityError("taken")), (400, "taken", False))
        self.assertEqual(self.answer(JsonDecodeException("Invalid Request")), (500, "Invalid Request", False))

    def test_database_failures_are_answered_with_a_500(self):
        self.assertEqual(self.answer(orm.DBConnectionError("down")), (500, "down", False))

    def test_the_rest_is_reported(self):
        self.assertEqual(self.answer(NotFound("no such URL")), (400, "no such URL", True))
        for error in (ValueError("x"), ResourceNotFoundException("x"), HTTPRequestException({"message": "x"})):
            self.assertEqual(self.answer(error), (500, "Something went wrong", True))

    def test_the_message_is_what_gets_logged_against_a_notification(self):
        self.assertEqual(str(BadRequestException("no address")), "no address")
        self.assertEqual(str(HTTPRequestException({"message": "refused"})), "{'message': 'refused'}")


class RequestTest(unittest.TestCase):

    def test_query_and_path_parameters(self):
        request = SimpleNamespace(args={"size": ["10", "20"], "id[]": ["1", "2"]}, match_info={"event": "e"})
        self.assertEqual(query_params(request), {"size": "10", "id": ["1", "2"], "event": "e"})

    def test_a_body_is_required(self):
        self.assertEqual(json_body(SimpleNamespace(json={})), {})
        with self.assertRaises(JsonDecodeException):
            json_body(SimpleNamespace(json=None))


class ModelTest(unittest.IsolatedAsyncioTestCase):

    def test_datetimes_are_stored_without_a_zone_in_utc(self):
        india = datetime.timezone(datetime.timedelta(hours=5, minutes=30))
        field = NaiveDatetimeField()
        aware = datetime.datetime(2026, 1, 1, 5, 30, tzinfo=india)
        self.assertEqual(field.to_python_value(aware), datetime.datetime(2026, 1, 1, 0, 0))
        self.assertIsNone(field.to_python_value(None))

    async def test_to_dict_leaves_out_enum_fields(self):
        provider = ProvidersDBModel(id=1, unique_identifier="a", provider="P", channel="sms", configuration={})
        values = await provider.to_dict()
        self.assertEqual((values["id"], values["unique_identifier"]), (1, "a"))
        self.assertNotIn("channel", values)


class CacheTest(unittest.IsolatedAsyncioTestCase):

    async def test_keys_and_values_stay_readable_by_the_previous_release(self):
        class Cache(redis_cache.RedisCache):
            _service_prefix, _key_prefix, _expire_in_sec = "core", "global", 3600

        client = MagicMock(set=AsyncMock(), get=AsyncMock(return_value='{"url":"a\\/b"}'))
        with patch.object(redis_cache, "_client", client):
            await Cache.set("k", {"url": "a/b"})
            self.assertEqual(await Cache.get("k"), {"url": "a/b"})
        client.set.assert_awaited_once_with("core:global:k", '{"url":"a\\/b"}', ex=3600)


class SQSTest(unittest.IsolatedAsyncioTestCase):

    async def test_publishing_is_tried_three_times_and_counting_reads_the_queue(self):
        queue = SQSQueue({})
        queue._queue_url = "http://queue/q"
        queue._client = MagicMock(
            send_message=AsyncMock(side_effect=ConnectionError("unreachable")),
            get_queue_attributes=AsyncMock(return_value={"Attributes": {"ApproximateNumberOfMessages": "4"}}))
        with patch("app.framework.sqs.logger"):
            self.assertFalse(await queue.send("{}"))
        self.assertEqual(queue._client.send_message.await_count, 3)
        self.assertEqual(await queue.message_count(), "4")


if __name__ == "__main__":
    unittest.main()
