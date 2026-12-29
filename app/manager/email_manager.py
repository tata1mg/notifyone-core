import logging
import json
import asyncio
import re as regex
from typing import List, Optional, Dict
from app.framework.exceptions import BadRequestException
from app.constants.notification_channels import NotificationChannels
from app.constants.email import Email
from app.repositories.email_content import EmailContentRepository
from app.repositories.event import EventRepository
from app.exceptions import NotFoundException, RequiredParamsException
from app.caches.notification_core_cache import CacheHelper
from app.utilities.utils import (
    current_utc_timestamp,
   get_event_unique_identifier,
    get_email_content_path,
)
from app.services.email import EmailHandler
from app.utilities.drivers.jinja import CustomJinjaEnvironment
from jinja2 import TemplateSyntaxError
from app.manager.generic_data_manager import GenericDataStoreManager
from app.repositories.generic_data_store import GenericDataRepository
from app.constants.error_messages import ErrorMessages
from app.models.notification_core.email_content import EmailContentModel
from app.manager.base_manager import BaseManager
from app.constants.constants import Event

logger = logging.getLogger()

# Components are written as {% include "name" %}, so their names stay simple.
component_name_pattern = regex.compile(r'[A-Za-z0-9_-]{1,100}')

class EmailManager(BaseManager):

    @classmethod
    async def filter_email(
        cls,
        event_id: Optional[int] = None,
        query_params: Optional[Dict] = None,
        email_templates: Optional[List] = None,
    ):
        if not email_templates:
            email_templates = await EmailContentRepository.get_email_templates(
                event_id, query_params
            )
        filtered_email_templates = [
            await cls._filtered_email_templates(email_template)
            for email_template in email_templates
        ]

        if event_id:
            filtered_email_templates = filtered_email_templates[0]

        result = {"email": filtered_email_templates}

        if not event_id and query_params and (not query_params.get('app_name') or not query_params.get('event_name')):
            result['start'] = query_params.get('start', Event.DEFAULT_OFFSET)
            result['size'] = query_params.get('size', Event.DEFAULT_LIMIT)
        return result 

    @classmethod
    async def _filtered_email_templates(cls, email_template: Dict):

        filtered_email_template = dict()
        if email_template:
            keys_required = [
                "id",
                "name",
                "description",
                "subject",
                "content",
                "updated_by",
                "event_id",
                "event_name",
                "app_name",
                "actions",
                "triggers_limit",
            ]
            for key, value in email_template.items():

                if key in keys_required:
                    if key in ["actions", "triggers_limit"]:
                        value = json.loads(value)
                        filtered_email_template[key] = value["email"]
                    else:
                        filtered_email_template[key] = value

            if email_template.get("content"):
                filtered_email_template[
                    "includes"
                ] = await cls.get_includes_in_template(email_template["content"])

            if email_template.get("event_id"):
                generic_data = await GenericDataRepository.get_data_store_entry(
                    email_template.get("event_id"), category="event_body"
                )

                if generic_data:
                    filtered_email_template["data"] = generic_data.data
                else:
                    filtered_email_template["data"] = dict()

        return filtered_email_template

    @classmethod
    async def get_includes_in_template(cls, template_content: str):
        includes = []
        for name in CustomJinjaEnvironment.get_included_names(template_content):
            template = await EmailContentRepository.get_email_content_from_name(name)
            if template:
                includes.append({"id": template.id, "name": name})
        return includes

    @classmethod
    async def update_email_template(cls, id, updated_by, data, **kwargs):
        if kwargs["payload"].get("subject") is None:
            raise BadRequestException("subject is missing in the paylaod")

        if kwargs["payload"].get("content") is None:
            raise BadRequestException("content is missing in the paylaod")

        to_update = {
            "subject": kwargs["payload"].get("subject"),
            "content": kwargs["payload"].get("content"),
            "updated_by": updated_by,
        }
        if kwargs["payload"].get("description") is not None:
            to_update.update({"description": kwargs["payload"].get("description")})

        if kwargs["payload"].get("name"):
            to_update.update({"name": kwargs["payload"].get("name")})

        template_ids_affected = await CacheHelper.get_preview_cache(
            user_id=updated_by, template_id=id
        )
        if not template_ids_affected:
            raise NotFoundException(
                "Run Preview Again"
            )
        template = await EmailContentRepository.get_email_content_from_template_id(id)
        # A component belongs to no event, so it has no trigger limit or sample data to save.
        if template.event_id:
            if not data:
                raise RequiredParamsException("data is missing in payload")
            await cls.update_trigger_limit(
                NotificationChannels.EMAIL.value, updated_by, **kwargs
            )
        to_update["updated"] = current_utc_timestamp()
        await EmailContentRepository.update_email_content(
            template_id=id, to_update=to_update
        )
        if template.event_id:
            await GenericDataStoreManager.update_or_insert_data_store_entry(
                kwargs["payload"].get("event_id"), data, updated_by
            )
        return {"message": "email template updated successfully"}

    @classmethod
    async def get_email_template_previews(
        cls,
        subject: str,
        content: str,
        template_id: str,
        send_email_to: str,
        data: Optional[Dict] = None,
    ):
        if subject is None:
            raise BadRequestException("Subject is missing in the payload template")

        if content is None:
            raise BadRequestException("Content is missing in the payload template")

        template_details = (
            await EmailContentRepository.get_email_content_from_template_id(
                id=template_id
            )
        )
        if not template_details:
            raise NotFoundException(
                "Template doesn't exist"
            )
        template_ids_affected = set()
        if template_details.event_id:
            template_ids_affected.add(template_details.id)
            template_details.content = content
            template_details.subject = subject
            template, subject = await cls.get_template_content(
                template_details,
                await EmailHandler.get_includes(content),
                send_email_to,
                data,
            )
            final_result = {"previews": {"content": template, "subject": subject}}
        else:
            cls._check_syntax(content)
            result = []
            # The edited component replaces its saved content.
            includes = await EmailHandler.get_all_includes()
            includes[template_details.name] = content
            for email_template, event in await cls._emails_using(template_details.name):
                preview = {"app_name": event.app_name, "event_name": event.event_name}
                sample = data or await GenericDataStoreManager.get_event_body(email_template.event_id)
                if not sample:
                    preview["error"] = "No preview: this email has no sample data yet"
                else:
                    try:
                        preview["content"], preview["subject"] = await cls.get_template_content(
                            email_template, includes, data=sample)
                    except BadRequestException as error:
                        raise BadRequestException("{}/{}: {}".format(event.app_name, event.event_name, error.error))
                template_ids_affected.add(email_template.id)
                result.append(preview)
            # A component that no email uses yet can still be saved.
            template_ids_affected = template_ids_affected or {int(template_id)}
            final_result = {"previews": result}
        await CacheHelper.create_preview_cache(
            send_email_to, template_id, list(template_ids_affected)
        )
        return final_result

    @classmethod
    async def get_template_content(
        cls,
        template_details: EmailContentModel,
        includes: Dict,
        send_email_to: Optional[str] = None,
        data: Optional[Dict] = None,
    ):
        event_id = template_details.event_id
        if data is None:
            data = await GenericDataStoreManager.get_event_body(event_id)
        if not data:
            raise NotFoundException(
                "Event data is not prepared"
            )
        try:
            template = await EmailHandler.render(template_details.content, data, includes)
            subject = template_details.subject or Email.SUBJECT
            subject = CustomJinjaEnvironment.render_text(subject, data)
        except Exception as error:
            raise BadRequestException(CustomJinjaEnvironment.describe_error(error))
        return template, subject

    @classmethod
    def _check_syntax(cls, content: str):
        try:
            CustomJinjaEnvironment.jinja_environment.parse(content)
        except TemplateSyntaxError as error:
            raise BadRequestException(CustomJinjaEnvironment.describe_error(error))

    @classmethod
    async def _emails_using(cls, name: str) -> list:
        """(template, event) of the emails that include the component, directly or through another."""
        emails = []
        for template_id in await EmailHandler.get_all_dependent_events(name):
            template = await EmailContentRepository.get_email_content_from_template_id(template_id)
            event = await EventRepository.get_events_by_id(template.event_id)
            if event and not event.is_deleted:
                emails.append((template, event))
        return emails

    @classmethod
    async def get_components(cls) -> dict:
        components = await EmailContentRepository.get_all_non_event_email_content()
        result = []
        for component in sorted(components, key=lambda item: item.name):
            result.append({
                "id": component.id,
                "name": component.name,
                "description": component.description,
                "content": component.content,
                "used_by": [{"app_name": event.app_name, "event_name": event.event_name}
                            for _, event in await cls._emails_using(component.name)],
            })
        return {"components": result}

    @classmethod
    async def delete_component(cls, template_id: int):
        component = await EmailContentRepository.get_email_content_from_template_id(template_id)
        if not component or component.event_id:
            raise NotFoundException("There is no such component")
        users = [template.name for template in
                 await EmailContentRepository.search_emails(content=component.name, size=200)
                 if template.id != component.id
                 and component.name in CustomJinjaEnvironment.get_included_names(template.content)]
        if users:
            raise BadRequestException("It is still used by: {}".format(", ".join(sorted(users))))
        await EmailContentRepository.delete_email_content(component.id)
        return {"message": "component deleted"}

    @classmethod
    async def include_email_template(
        cls, name, content, description, subject, user_email
    ):
        if not name:
            raise RequiredParamsException(
                ErrorMessages.REQUIRED_FIELD.value.format(
                    NotificationChannels.EMAIL.value, Email.NAME
                )
            )
        if not content:
            raise RequiredParamsException(
                ErrorMessages.REQUIRED_FIELD.value.format(
                    NotificationChannels.EMAIL.value, Email.CONTENT
                )
            )

        if not component_name_pattern.fullmatch(name):
            raise BadRequestException("Use only letters, numbers, - and _ in a name")
        if await EmailContentRepository.name_exists(name):
            raise BadRequestException("The name {} is already taken".format(name))
        cls._check_syntax(content)

        subject = subject or Email.SUBJECT
        description = description or ""
        unique_identifier = name
        path = get_email_content_path(unique_identifier)
        email = {
            "description": description,
            "subject": subject,
            "content": content,
            "name": unique_identifier,
            "path": path,
            "updated_by": user_email,
        }
        result = await EmailContentRepository.create_email_entry(email)
        response = {
            "id": result.id,
            "name": result.name,
            "path": result.path,
            "content": result.content,
            "subject": result.subject,
            "updated_by": user_email,
        }
        return response

class CreateEmailEvent:
    """
    Class for creating new Email events or adding its action in the existing event.
    """
    @classmethod
    def prepare_event_actions(cls, data: Dict):
        """
        This function is used to prepare email action in dict for event .
        :param data: dict containing different event's field.
        :param actions : dict of actions to be added in events
        :return: dict
        """
        actions = {}
        actions[NotificationChannels.EMAIL.value] = data.get(
            NotificationChannels.EMAIL.value
        )
        return actions

    @classmethod
    async def get_data_for_event(
        cls,
        data: Dict,
        app_name: str,
        event_name: str,
        user_email: str,
        event_id: Optional[int] = None,
    ):
        """
        This function is used to get email data for event .
        :param data: dict containing email fields.
        :return: dict
        """
        subject = data.get(Email.SUBJECT)
        if not subject:
            raise RequiredParamsException(
                ErrorMessages.REQUIRED_FIELD.value.format(
                    NotificationChannels.EMAIL.value, Email.SUBJECT
                )
            )

        content = data.get(Email.CONTENT)
        if not content:
            raise RequiredParamsException(
                ErrorMessages.REQUIRED_FIELD.value.format(
                    NotificationChannels.EMAIL.value, Email.CONTENT
                )
            )

        description = data.get(Email.DESCRIPTION, "")
        unique_identifier = get_event_unique_identifier(event_name, app_name)
        path = get_email_content_path(unique_identifier)
        email = {
            "subject": subject,
            "description": description,
            "content": content,
            "name": unique_identifier,
            "path": path,
            "updated_by": user_email,
        }
        if event_id:
            email_data_db = (
                await EmailContentRepository.get_email_content_from_event_id(event_id)
            )
            if email_data_db:
                raise BadRequestException(
                    ErrorMessages.ACTION_ALREADY_ADDED_ERROR.value.format(
                        NotificationChannels.EMAIL.value
                    )
                )
        return email

    @classmethod
    async def create_post_event_entry(cls, email, event_id):
        """
        This is used to create email entry
        :param email: dict containing email data
        :param event_id: id of the event.
        :return: None
        """
        if not email:
            raise NotFoundException(
                ErrorMessages.EMAIL_DATA_NOT_FOUND_ERROR.value
            )
        email["event_id"] = event_id
        await EmailContentRepository.create_email_entry(email=email)
