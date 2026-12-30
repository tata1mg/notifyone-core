from app.framework import http
from app.framework.exceptions import BadRequestException, NotFoundException
from app.framework.settings import CONFIG

from app.constants import NotificationChannels, Providers

from app.repositories.providers import ProvidersRepository
from app.repositories.providers_default_priority import ProvidersDefaultPriorityRepository
from app.utilities.utils import epoch_to_str_date


class DashboardProvidersScreen:

    @classmethod
    def _complete_configuration(cls, configuration: dict, provider: dict, saved: dict = None) -> dict:
        """
        Fill what may be left empty and check the values that are restricted.
        :param saved: the stored configuration, whose secrets are kept when none is given.
        """
        configuration = dict(configuration)
        for key in provider.get("secret", []):
            if saved and not configuration.get(key):
                configuration[key] = saved.get(key, "")
        for key in provider.get("optional", []):
            if configuration.get(key) is None:
                configuration[key] = ""
        for key, choices in provider.get("choices", {}).items():
            configuration[key] = configuration.get(key) or choices[0]
            if configuration[key] not in choices:
                raise BadRequestException("{} must be one of: {}".format(key, ", ".join(choices)))
        cls._verify_input_configuration(configuration, provider["configuration"])
        if "optional" in provider:
            required = [key for key in provider["configuration"] if key not in provider["optional"]]
            empty = [key for key in required if configuration[key] == ""]
            if empty:
                raise BadRequestException("Config details missing or invalid: {}".format(", ".join(empty)))
        port = configuration.get("SMTP_PORT")
        if port is not None and not str(port).isdigit():
            raise BadRequestException("SMTP_PORT must be a number")
        return configuration

    @classmethod
    async def _set_as_default_if_first(cls, channel: NotificationChannels, unique_identifier: str):
        """Sends need a default priority, so the first provider of a channel becomes it."""
        try:
            await ProvidersDefaultPriorityRepository.get_channel_priority(channel)
        except NotFoundException:
            await ProvidersDefaultPriorityRepository.add_new_priority(channel, [unique_identifier])

    @classmethod
    async def send_test_email(cls, data: dict):
        await cls._send_test("EMAIL", ("unique_identifier", "to", "sender_address"), data, "email")
        return {"message": "Test email sent"}

    @classmethod
    async def send_test_slack(cls, data: dict):
        await cls._send_test("SLACK", ("unique_identifier", "to"), data, "message")
        return {"message": "Test message sent"}

    @classmethod
    async def _send_test(cls, channel: str, fields: tuple, data: dict, what: str):
        """Has the Handler send one message through the provider, to check its settings."""
        missing = [key for key in fields if not data.get(key)]
        if missing:
            raise BadRequestException("Missing: {}".format(", ".join(missing)))
        host = (CONFIG["DISPATCH_NOTIFICATION_REQUEST"].get(channel) or {}).get("SYNC_CHANNEL", {}).get("HOST")
        if not host:
            raise BadRequestException("{} is not set up in the Core settings".format(channel.title()))
        try:
            status, body = await http.request(
                "POST", "{}/providers/{}/test".format(host, channel.lower()),
                headers={"content-type": "application/json"},
                data={key: data[key] for key in fields}, timeout=30)
        except Exception:
            raise BadRequestException("Could not reach the Handler to send the {}".format(what))
        if status != 200:
            raise BadRequestException((body.get("error") or {}).get("message") or "The {} could not be sent".format(what))

    @classmethod
    def _verify_input_configuration(cls, configuration: dict, sample: dict):
        invalid = cls._invalid_configuration_keys(configuration, sample)
        if invalid:
            raise BadRequestException("Config details missing or invalid: {}".format(", ".join(invalid)))

    @classmethod
    def _invalid_configuration_keys(cls, configuration: dict, sample: dict, prefix: str = "") -> list:
        invalid = list()
        for key, expected in sample.items():
            if key not in configuration or not isinstance(expected, type(configuration[key])):
                invalid.append(prefix + key)
            elif isinstance(expected, dict):
                invalid += cls._invalid_configuration_keys(configuration[key], expected, prefix + key + ".")
        return invalid

    @classmethod
    async def add_new_provider(cls, data):
        # Input validation
        unique_identifier = data.get("unique_identifier")
        channel = data.get("channel") or None
        provider = data.get("provider") or None
        channel_enum = NotificationChannels.get_enum(channel)
        provider_enum = Providers.get_enum_from_code(provider)
        configuration = data.get("configuration") or dict()
        if not unique_identifier:
            raise BadRequestException("unique_identifier missing")
        if not channel_enum:
            raise BadRequestException("Invalid channel")
        if not provider_enum:
            raise BadRequestException("Invalid provider")
        if not configuration:
            raise BadRequestException("Missing configuration")

        # Validate providers configuration
        configuration = cls._complete_configuration(configuration, provider_enum.value)

        # Save details
        provider_model = await ProvidersRepository.add_new_provider(channel_enum, provider_enum, unique_identifier, configuration)
        await cls._set_as_default_if_first(channel_enum, unique_identifier)

        return {
            "message": "Provider saved successfully",
            "provider": {
                "provider": provider_model.provider,
                "unique_identifier": provider_model.unique_identifier,
                "channel": provider_model.channel,
                "status": provider_model.status.value,
                "last_updated": epoch_to_str_date(provider_model.updated)
            }
        }

    @classmethod
    async def update_provider(cls, data):
        # Input validation
        unique_identifier = data.get("unique_identifier")
        configuration = data.get("configuration") or dict()
        disable = True if data.get("enabled") is False else False
        if not unique_identifier:
            raise BadRequestException("unique_identifier missing")
        if not configuration:
            raise BadRequestException("Missing configuration")

        # Fetch existing row
        provider_model = await ProvidersRepository.get_provider_by_unique_id(unique_identifier)

        channel = provider_model.channel
        provider_enum = Providers.get_enum_from_code(provider_model.provider)

        # Validate providers configuration
        configuration = cls._complete_configuration(configuration, provider_enum.value, provider_model.configuration)

        # Update details
        updated_provider = await ProvidersRepository.update_provider(unique_identifier, disable=disable, configuration=configuration)

        return {
            "message": "Provider updated successfully",
            "provider": {
                "provider": updated_provider.provider,
                "unique_identifier": updated_provider.unique_identifier,
                "channel": updated_provider.channel,
                "status": updated_provider.status.value,
                "last_updated": epoch_to_str_date(updated_provider.updated)
            }
        }

    @classmethod
    async def get_configured_providers(cls, limit, offset):
        final_list = list()
        providers = await ProvidersRepository.get_configured_providers(limit=limit, offset=offset)
        for provider in providers:
            final_list.append(
                {
                    "name": Providers.get_enum_from_code(provider.provider).value["name"],
                    "provider": provider.provider,
                    "unique_identifier": provider.unique_identifier,
                    "channel": provider.channel,
                    "status": provider.status.value,
                    "last_updated": epoch_to_str_date(provider.updated)
                }
            )
        total_count = await ProvidersRepository.total_count()
        return {
            "title": "Configured Providers",
            "sub_title": "List of all active/disabled providers configured in the system",
            "limit": limit,
            "offset": offset,
            "total": total_count,
            "providers": final_list
        }

    @classmethod
    async def get_channels_and_providers(cls):
        channel_providers = dict()
        for channel in NotificationChannels.get_all_values():
            channel_providers[channel] = {
                "name": channel.title(),
                "code": channel,
                "providers": Providers.get_channel_providers_details(NotificationChannels.get_enum(channel))
            }
        return {
            "message": "List for channels along with their respective providers",
            "channels": NotificationChannels.get_all_values(),
            "channel_providers": channel_providers
        }
