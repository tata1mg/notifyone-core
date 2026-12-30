import logging

from app.constants import ErrorMessages, NotificationChannels, NotificationRequestLogStatus
from app.exceptions import NoSendAddressFoundException
from app.framework.settings import CONFIG
from app.models.notification_core import EventModel
from app.repositories.slack_content import SlackContentRepository
from app.service_clients.publisher import PublishResult
from app.utilities import dispatch_notification_request_common_payload
from app.utilities.slack import render_slack_message

from .abstract_handler import AbstractHandler
from .logging import NotificationRequestLog

logger = logging.getLogger()


class SlackHandler(AbstractHandler):
    _dispatch_notification_config = CONFIG["DISPATCH_NOTIFICATION_REQUEST"]
    _channel = NotificationChannels.SLACK.value
    # Absent in settings written before Slack was added.
    _channel_config = _dispatch_notification_config.get("SLACK")

    @classmethod
    def setup(cls):
        if cls._channel_config:
            super().setup()

    @classmethod
    async def handle(cls, event: EventModel, request_body, notification_request_log_row):
        status = NotificationRequestLogStatus.INITIATED
        message = None
        notification_body = None
        try:
            send_address = NotificationChannels.get_sent_to_for_channel(cls._channel, request_body)
            if not send_address:
                raise NoSendAddressFoundException(ErrorMessages.NO_SEND_ADDRESS_FOUND.value)
            if not cls._dispatch_notification:
                raise Exception("Slack is not set up in DISPATCH_NOTIFICATION_REQUEST of the Core settings")
            template = await SlackContentRepository.get_slack_content_from_event_id(event.id)
            notification_body = await render_slack_message(template.content, request_body["body"])
            data = dispatch_notification_request_common_payload(
                event.id, event.event_name, event.app_name, cls._channel, notification_request_log_row.id)
            data.update({"message": notification_body, "to": send_address[0]})
            result = await cls._dispatch_notification.publish(payload=data, priority=event.priority)
        except NoSendAddressFoundException as error:
            status = NotificationRequestLogStatus.NOT_ELIGIBLE
            message = str(error)
            result = PublishResult(is_success=False, status=status, message=message)
        except Exception as error:
            status = NotificationRequestLogStatus.FAILED
            message = str(error)
            result = PublishResult(is_success=False, status=status, message=message)
            result.unhandled_exception = True
            logger.exception(error)
        finally:
            await NotificationRequestLog.update_notification_request_processed_status(
                notification_request_log_row.id, message=message, status=status.value,
                content=notification_body, channel=NotificationChannels.SLACK,
                request_id=request_body["request_id"])
        return result
