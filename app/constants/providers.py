from app.constants.custom_enum import CustomEnum

from app.constants import NotificationChannels


class ProvidersStatus(CustomEnum):
    ACTIVE = "active"
    DISABLED = "disabled"


class Providers(CustomEnum):

    SLACK = {
        "name": "Slack",
        "code": "SLACK",
        "logo": "https://raw.githubusercontent.com/tata1mg/notifyone-core/refs/heads/main/media/logo/slack.svg",
        "channels": [
            NotificationChannels.SLACK.value
        ],
        "configuration": {
            "SLACK_BOT_TOKEN": ""
        },
        "optional": [],
        # Never sent back to the dashboard.
        "secret": ["SLACK_BOT_TOKEN"],
    }

    SMTP = {
        "name": "SMTP",
        "code": "SMTP",
        "logo": "https://raw.githubusercontent.com/tata1mg/notifyone-core/refs/heads/main/media/logo/smtp.svg",
        "channels": [
            NotificationChannels.EMAIL.value
        ],
        "configuration": {
            "SMTP_HOST": "",
            "SMTP_PORT": "",
            "SMTP_SECURITY": "",
            "SMTP_USERNAME": "",
            "SMTP_PASSWORD": ""
        },
        # May be left empty.
        "optional": ["SMTP_SECURITY", "SMTP_USERNAME", "SMTP_PASSWORD"],
        # Never sent back to the dashboard.
        "secret": ["SMTP_PASSWORD"],
        # The first is used when the field is left empty.
        "choices": {"SMTP_SECURITY": ["starttls", "tls", "none"]},
    }

    AWS_SES = {
        "name": "AWS SES",
        "code": "AWS_SES",
        "logo": "https://raw.githubusercontent.com/tata1mg/notifyone-core/refs/heads/notifyone/issues/14/media/logo/aws-ses.svg",
        "channels": [
            NotificationChannels.EMAIL.value
        ],
        "configuration": {
            "AWS_REGION": ""
        }
    }

    SPARK_POST = {
        "name": "Spark Post",
        "code": "SPARK_POST",
        "logo": "https://raw.githubusercontent.com/tata1mg/notifyone-core/refs/heads/notifyone/issues/14/media/logo/sparkpost.png",
        "channels": [
            NotificationChannels.EMAIL.value
        ],
        # Never sent back to the dashboard.
        "secret": ["API_KEY", "AWS_ACCESS_KEY_SECRET"],
        "configuration": {
            "API_KEY": "",
            "AWS_ACCESS_KEY_ID": "",
            "AWS_ACCESS_KEY_SECRET": "",
        }
    }

    AWS_SNS = {
        "code": "AWS_SNS",
        "name": "AWS SNS",
        "logo": "https://raw.githubusercontent.com/tata1mg/notifyone-core/refs/heads/notifyone/issues/14/media/logo/aws-sns.svg",
        "channels": [
            NotificationChannels.SMS.value
        ],
        # Never sent back to the dashboard.
        "secret": ["AWS_SECRET_ACCESS_KEY"],
        "configuration": {
            "REGION_NAME": "",
            "AWS_ACCESS_KEY_ID": "",
            "AWS_SECRET_ACCESS_KEY": "",
            "SNS_ENDPOINT_URL": "",
            "MESSAGE_ATTRIBUTES": {
                "sms_type": "",
                "sender_id": ""
            }
        }
    }

    PLIVO = {
        "name": "Plivo",
        "code": "PLIVO",
        "logo": "https://raw.githubusercontent.com/tata1mg/notifyone-core/refs/heads/notifyone/issues/14/media/logo/plivo.svg",
        "channels": [
            NotificationChannels.SMS.value
        ],
        # Never sent back to the dashboard.
        "secret": ["PLIVO_AUTH_TOKEN"],
        "configuration": {
            "PLIVO_AUTH_ID": "",
            "PLIVO_AUTH_TOKEN": "",
            "PLIVO_SENDER_ID": "",
            "PLIVO_CALLBACK_URL": ""
        }
    }

    SMS_COUNTRY = {
        "name": "Sms Country",
        "code": "SMS_COUNTRY",
        "logo": "https://raw.githubusercontent.com/tata1mg/notifyone-core/refs/heads/notifyone/issues/14/media/logo/sms-country.png",
        "channels": [
            NotificationChannels.SMS.value
        ],
        # Never sent back to the dashboard.
        "secret": ["SMS_COUNTRY_PASSWORD"],
        "configuration": {
            "SMS_COUNTRY_USERNAME": "",
            "SMS_COUNTRY_PASSWORD": "",
            "SMS_COUNTRY_SENDER_ID": "",
            "SMS_COUNTRY_URL": ""
        }
    }

    FCM = {
        "name": "Google Firebase",
        "code": "FCM",
        "logo": "https://raw.githubusercontent.com/tata1mg/notifyone-core/refs/heads/notifyone/issues/14/media/logo/fcm.svg",
        "channels": [
            NotificationChannels.PUSH.value
        ],
        # Never sent back to the dashboard.
        "secret": ["AUTH_KEY"],
        "configuration": {
            "AUTH_KEY": ""
        }
    }

    INTERAKT = {
        "name": "Interakt For Whatsapp",
        "code": "INTERAKT",
        "logo": "https://raw.githubusercontent.com/tata1mg/notifyone-core/refs/heads/notifyone/issues/14/media/logo/interakt.png",
        "channels": [
            NotificationChannels.WHATSAPP.value
        ],
        # Never sent back to the dashboard.
        "secret": ["AUTHORIZATION_TOKEN"],
        "configuration": {
            "CAPACITY": 0,
            "AUTHORIZATION_TOKEN": ""
        }
    }

    @classmethod
    def is_valid_provider_code(cls, code) -> bool:
        return code in [value["code"] for value in cls.get_all_values()]

    @classmethod
    def get_channel_providers(cls, channel: NotificationChannels) -> list:
        channel_providers = list()
        for provider_configuration in cls.get_all_values():
            if channel.value in provider_configuration["channels"]:
                channel_providers.append(provider_configuration["code"])
        return channel_providers

    @classmethod
    def get_channel_providers_details(cls, channel: NotificationChannels) -> list:
        channel_providers_details = list()
        for provider_configuration in cls.get_all_values():
            if channel.value in provider_configuration["channels"]:
                channel_providers_details.append(
                    {
                        "name": provider_configuration["name"],
                        "code": provider_configuration["code"],
                        "logo": provider_configuration["logo"]
                    }
                )
        return channel_providers_details

    @classmethod
    def get_enum_from_code(cls, code: str):
        for custom_enum in cls:
            if code == custom_enum.value["code"]:
                return custom_enum
        return None

