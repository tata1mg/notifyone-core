import logging
from typing import Optional
from app.framework.settings import CONFIG
from app.framework.exceptions import BadRequestException
from app.constants import NotificationChannels, NotificationRequestLogStatus, Email, ErrorMessages
from app.exceptions import NoSendAddressFoundException, AppNotConfigured
from app.utilities.drivers import CustomJinjaEnvironment
from app.models.notification_core import EventModel, EmailContentModel, AppsModel
from app.repositories.email_content import EmailContentRepository
from app.repositories.apps import AppsRepository
from app.utilities import run_in_thread, dispatch_notification_request_common_payload, is_notification_allowed_for_email
from app.service_clients.publisher import PublishResult
from .abstract_handler import AbstractHandler
from .logging import NotificationRequestLog
from app.constants import EventPriority

logger = logging.getLogger()


class EmailHandler(AbstractHandler):

    _dispatch_notification_config = CONFIG['DISPATCH_NOTIFICATION_REQUEST']
    _channel = NotificationChannels.EMAIL.value
    _channel_config = _dispatch_notification_config['EMAIL']

    @classmethod
    async def handle(cls, event: EventModel, request_body, notification_request_log_row):
        # TODO check for invalid email ID (this is being stored in a redis set in lara | Skipping for now, requirement
        #  analysis to be done first before implementing the same here. Redis set contains just 2 emails as of now.)
        # TODO Push to SNS
        # TODO Update analytics log
        unhandled_exception = False
        status = NotificationRequestLogStatus.INITIATED
        message = None
        email_body = None
        try:

            send_address = NotificationChannels.get_sent_to_for_channel(NotificationChannels.EMAIL.value, request_body)

            if not send_address:
                raise NoSendAddressFoundException(ErrorMessages.NO_SEND_ADDRESS_FOUND.value)

            # Currently, we support only one email id in send_address
            send_address = send_address[0]

            if not is_notification_allowed_for_email(send_address):
                raise NoSendAddressFoundException(ErrorMessages.SEND_ADDRESS_NOT_ALLOWED_ON_TEST_ENV.value)

            app = await AppsRepository.get_app_by_name(event.app_name)
            if not app:
                raise AppNotConfigured(ErrorMessages.APP_NOT_CONFIGURED.value)

            email_subject, email_body = await cls.get_email_subject_and_body(event, request_body)
            data = dispatch_notification_request_common_payload(
                event.id, event.event_name, event.app_name, NotificationChannels.EMAIL.value,
                notification_request_log_row.id
            )
            email_channel_data = request_body["channels"]["email"]
            attachments = request_body['attachments']
            result = await cls.publish(app, email_channel_data, data, send_address, email_subject, email_body, attachments=attachments, priority=event.priority)
        except NoSendAddressFoundException as ne:
            status = NotificationRequestLogStatus.NOT_ELIGIBLE
            message = str(ne)
            result = PublishResult(
                is_success=False, status=status, message=message
            )
        except AppNotConfigured as ane:
            status = NotificationRequestLogStatus.NOT_ELIGIBLE
            message = str(ane)
            result = PublishResult(
                is_success=False, status=status, message=message
            )
        except Exception as e:
            status = NotificationRequestLogStatus.FAILED
            message = str(e)
            result = PublishResult(
                is_success=False, status=status, message=message
            )
            result.unhandled_exception = True
            logger.exception(e)
        finally:
            # update notification request log status
            await NotificationRequestLog.update_notification_request_processed_status(
                notification_request_log_row.id, 
                message=message,
                status=status.value,
                content=email_body,
                channel=NotificationChannels.EMAIL,
                request_id=request_body['request_id'],
            )
        return result

    @classmethod
    async def publish(cls, app: AppsModel, email_channel_data, data, recipient, subject, body, attachments=None, priority:EventPriority = EventPriority.LOW):
        cc = email_channel_data.get('cc')
        bcc = email_channel_data.get('bcc')
        sender = {
            'reply_to': email_channel_data.get('reply_to') or app.email.reply_to,
            'name': email_channel_data.get('sender', {}).get('name') or app.email.sender.name,
            'address': email_channel_data.get('sender', {}).get('address') or app.email.sender.address
        }
        data.update({
            'subject': subject,
            'message': body,
            'to': recipient,
            'files': attachments,
            'cc': cc,
            'bcc': bcc,
            'sender': sender
        })
        return await cls._dispatch_notification.publish(payload=data, priority=priority)
    
    @classmethod
    async def get_email_subject_and_body(cls, event: EventModel, request_body: dict):
        email_body, raw_subject = await cls.get_email_details(event, request_body['body'])
        email_channel_data = request_body["channels"]["email"]
        subject = email_channel_data.get('subject') or raw_subject or ''
        subject = await CustomJinjaEnvironment.render_text_async(subject, request_body['body'])
        return subject, email_body

    @classmethod
    async def get_email_details(cls, event: EventModel, data: dict):
        email_content = await EmailContentRepository.get_email_content_from_event_id(event.id)
        # Future Scope : Handle support for Multiple templates
        if not email_content:
            raise BadRequestException('No email template for event : {}'.format(event.id))
        includes = await cls.get_includes(email_content.content)
        email_body = await cls.render(email_content.content, data, includes)
        return email_body, email_content.subject

    @classmethod
    async def render(cls, content: str, data: dict, includes: dict):
        """The one place email bodies are rendered, so that a preview matches what is sent."""
        return await run_in_thread(CustomJinjaEnvironment.render_email, content, data, includes)

    @classmethod
    async def get_includes(cls, content: str) -> dict:
        """Content of the include templates, by name. Only read when the content has Jinja tags."""
        if '{%' not in (content or ''):
            return {}
        return await cls.get_all_includes()

    @classmethod
    async def get_all_includes(cls) -> dict:
        email_contents = await EmailContentRepository.get_all_non_event_email_content()
        return {email_content.name: email_content.content for email_content in email_contents}

    @classmethod
    async def get_all_dependent_events(cls, name: str) -> list:
        """Ids of the event templates that include the named template, directly or through another."""
        event_templates, seen, to_check = [], {name}, [name]
        while to_check:
            included = to_check.pop()
            for template in await EmailContentRepository.search_emails(content=included, size=200):
                if included not in CustomJinjaEnvironment.get_included_names(template.content):
                    continue
                if template.event_id:
                    if template.id not in event_templates:
                        event_templates.append(template.id)
                elif template.name not in seen:
                    seen.add(template.name)
                    to_check.append(template.name)
        return event_templates
