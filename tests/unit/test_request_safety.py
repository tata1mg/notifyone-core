"""Values from a request stay out of the SQL, and stored secrets stay out of the dashboard."""
import unittest
from unittest.mock import AsyncMock, patch

from app.constants import Providers
from app.framework.exceptions import BadRequestException
from app.repositories.email_content import EmailContentRepository
from app.repositories.event import EventRepository
from app.repositories.orm import ORMWrapper
from app.repositories.push_notification import PushNotificationRepository
from app.repositories.sms_content import SmsContentRepository
from app.repositories.whatsapp_content import WhatsappContentRepository
from app.services.form.forms.update_provider.parent import UpdateProviderForm
from app.utilities.utils import query_filters

QUERIES = (EventRepository.get_all_templates, EmailContentRepository.get_email_templates,
           SmsContentRepository.get_sms_templates, PushNotificationRepository.get_push_notification_templates,
           WhatsappContentRepository.get_whatsapp_templates)
TEXT = "o'brien; --"


class EventQueryTest(unittest.IsolatedAsyncioTestCase):

    def test_names_become_values(self):
        where, values = query_filters({"app_name": TEXT, "event_name": "order"})
        self.assertEqual(where, " and event.app_name = $1 and event.event_name = $2")
        self.assertEqual(values, [TEXT, "order"])

    async def test_every_list_query_binds_its_values(self):
        for query in QUERIES:
            with patch.object(ORMWrapper, "raw_sql", AsyncMock(return_value=[{}])) as raw_sql:
                await query(query_params={"app_name": TEXT, "start": "0", "size": "5"})
            sql, values = raw_sql.await_args.args
            self.assertNotIn(TEXT, sql)
            self.assertEqual(values, [TEXT])

    async def test_numbers_must_be_numbers(self):
        for query in QUERIES:
            for params in ({"size": "5; --"}, {"start": "-1"}):
                with patch.object(ORMWrapper, "raw_sql", AsyncMock()) as raw_sql, \
                        self.assertRaises(BadRequestException):
                    await query(query_params=params)
                raw_sql.assert_not_awaited()


class ProviderSecretTest(unittest.IsolatedAsyncioTestCase):

    async def test_the_edit_form_sends_no_secret_back(self):
        for provider in Providers.get_all_values():
            configuration = {key: (value if isinstance(value, (int, dict)) else "stored-" + key)
                             for key, value in provider["configuration"].items()}
            if "MESSAGE_ATTRIBUTES" in configuration:
                configuration["MESSAGE_ATTRIBUTES"] = {"sms_type": "x", "sender_id": "y"}
            secrets = [key for key in configuration
                       if any(word in key for word in ("PASSWORD", "TOKEN", "SECRET", "API_KEY", "AUTH_KEY"))]
            self.assertEqual(sorted(secrets), sorted(provider.get("secret", [])), provider["code"])
            components = await UpdateProviderForm._UpdateProviderForm__get_components_recursively(
                configuration, configuration, provider)
            sent = str({key: vars(component) for key, component in components.items()})
            for key in secrets:
                self.assertNotIn("stored-" + key, sent, provider["code"])
