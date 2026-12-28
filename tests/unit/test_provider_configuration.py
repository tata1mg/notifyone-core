import unittest

from app.framework.exceptions import BadRequestException

from app.constants import Providers
from app.services.dashboard.providers import DashboardProvidersScreen


def verify(code, configuration):
    sample = Providers.get_enum_from_code(code).value["configuration"]
    DashboardProvidersScreen._verify_input_configuration(configuration, sample)


class ProviderConfigurationTest(unittest.TestCase):

    def test_complete_configuration_passes(self):
        verify("INTERAKT", {"CAPACITY": 10, "AUTHORIZATION_TOKEN": "t"})

    def test_error_names_every_missing_key(self):
        with self.assertRaises(BadRequestException) as raised:
            verify("PLIVO", {"PLIVO_AUTH_ID": "a", "PLIVO_AUTH_TOKEN": "t"})
        self.assertIn("PLIVO_SENDER_ID, PLIVO_CALLBACK_URL", str(raised.exception))

    def test_error_names_nested_and_wrongly_typed_keys(self):
        with self.assertRaises(BadRequestException) as raised:
            verify("AWS_SNS", {
                "REGION_NAME": "r",
                "AWS_ACCESS_KEY_ID": "i",
                "AWS_SECRET_ACCESS_KEY": "s",
                "SNS_ENDPOINT_URL": 1,
                "MESSAGE_ATTRIBUTES": {"sms_type": "Transactional"},
            })
        self.assertIn("SNS_ENDPOINT_URL, MESSAGE_ATTRIBUTES.sender_id", str(raised.exception))
