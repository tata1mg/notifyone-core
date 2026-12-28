"""Setting up an SMTP provider from the dashboard."""
import copy
import unittest
from unittest.mock import AsyncMock, patch

from app.constants import NotificationChannels, Providers
from app.framework.exceptions import BadRequestException, NotFoundException
from app.services import abstract_handler
from app.services.dashboard import providers as screen
from app.services.email import EmailHandler
from app.services.form.forms.add_provider.parent import AddProviderForm

SMTP = Providers.SMTP.value
Screen = screen.DashboardProvidersScreen


class SmtpConfigurationTest(unittest.TestCase):

    def test_only_host_and_port_are_required(self):
        configuration = Screen._complete_configuration({"SMTP_HOST": "mail", "SMTP_PORT": "25"}, SMTP)
        self.assertEqual(configuration, {"SMTP_HOST": "mail", "SMTP_PORT": "25", "SMTP_SECURITY": "starttls",
                                         "SMTP_USERNAME": "", "SMTP_PASSWORD": ""})

    def test_wrong_values_are_refused(self):
        for configuration in ({"SMTP_PORT": "25"}, {"SMTP_HOST": "mail", "SMTP_PORT": ""},
                              {"SMTP_HOST": "mail", "SMTP_PORT": "x"},
                              {"SMTP_HOST": "mail", "SMTP_PORT": "25", "SMTP_SECURITY": "ssl"}):
            with self.assertRaises(BadRequestException):
                Screen._complete_configuration(configuration, SMTP)

    def test_an_empty_password_keeps_the_stored_one(self):
        given = {"SMTP_HOST": "mail", "SMTP_PORT": "25", "SMTP_PASSWORD": ""}
        self.assertEqual(Screen._complete_configuration(given, SMTP, {"SMTP_PASSWORD": "old"})["SMTP_PASSWORD"], "old")


class SmtpSetupTest(unittest.IsolatedAsyncioTestCase):

    async def test_the_first_provider_of_a_channel_becomes_the_default(self):
        repository = screen.ProvidersDefaultPriorityRepository
        with patch.object(repository, "get_channel_priority", AsyncMock(side_effect=NotFoundException("none"))), \
                patch.object(repository, "add_new_priority", AsyncMock()) as add:
            await Screen._set_as_default_if_first(NotificationChannels.EMAIL, "mail")
        add.assert_awaited_once_with(NotificationChannels.EMAIL, ["mail"])

    async def test_test_email_shows_why_it_failed(self):
        data = {"unique_identifier": "mail", "to": "to@example.com", "sender_address": "from@example.com"}
        reply = AsyncMock(return_value=(400, {"error": {"message": "bad login"}}))
        with patch.object(screen.http, "request", reply), self.assertRaisesRegex(BadRequestException, "bad login"):
            await Screen.send_test_email(data)

    def test_sending_setup_leaves_the_handler_address_in_the_settings(self):
        channel = copy.deepcopy(EmailHandler._channel_config)
        with patch.object(EmailHandler, "_channel_config", channel), \
                patch.object(EmailHandler, "_dispatch_notification", None, create=True), \
                patch.object(abstract_handler, "SQSWrapper"), patch.object(abstract_handler, "RestApiClientWrapper"):
            EmailHandler.setup()
        self.assertIn("HOST", channel["SYNC_CHANNEL"])

    async def test_security_is_a_choice_in_the_form(self):
        form = await AddProviderForm.get_with_params(channel=NotificationChannels.EMAIL, provider=Providers.SMTP)
        security = form.components["configuration"].components["SMTP_SECURITY"]
        self.assertEqual([option.value for option in security.options], ["starttls", "tls", "none"])


if __name__ == "__main__":
    unittest.main()
