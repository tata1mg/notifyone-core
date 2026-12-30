import json
from typing import List, Optional, Dict

from app.framework.exceptions import BadRequestException
from app.repositories.slack_content import SlackContentRepository
from app.repositories.generic_data_store import GenericDataRepository
from app.constants.notification_channels import NotificationChannels
from app.manager.generic_data_manager import GenericDataStoreManager
from app.manager.base_manager import BaseManager
from app.utilities import current_utc_timestamp
from app.utilities.slack import render_slack_message
from app.constants.constants import Event, TriggerLimit
from app.constants.slack import Slack
from app.constants.error_messages import ErrorMessages
from app.exceptions import RequiredParamsException


class SlackManager(BaseManager):

    @classmethod
    async def filter_slack(cls, event_id: Optional[int] = None, query_params: Optional[Dict] = None,
                           slack_templates: Optional[List] = None):
        if not slack_templates:
            slack_templates = await SlackContentRepository.get_slack_templates(event_id, query_params)
        templates = [await cls._filter_slack_template(template) for template in slack_templates]
        result = {"slack": templates[0] if event_id else templates}
        if not event_id and query_params and (not query_params.get('app_name') or not query_params.get('event_name')):
            result['start'] = query_params.get('start', Event.DEFAULT_OFFSET)
            result['size'] = query_params.get('size', Event.DEFAULT_LIMIT)
        return result

    @classmethod
    async def _filter_slack_template(cls, template: Dict):
        channel = NotificationChannels.SLACK.value
        result = {key: template[key] for key in ("event_name", "app_name", "id", "content", "event_id")
                  if key in template}
        if "actions" in template:
            result["actions"] = json.loads(template["actions"]).get(channel, 0)
        if "triggers_limit" in template:
            # Events made before Slack was added have no limit for it.
            result["triggers_limit"] = json.loads(template["triggers_limit"]).get(channel, TriggerLimit.SINGLE.value)
        if template.get("event_id"):
            stored = await GenericDataRepository.get_data_store_entry(template["event_id"], category="event_body")
            result["data"] = stored.data if stored else dict()
        return result

    @classmethod
    async def update_slack_template(cls, slack_id, data, agent_id, **kwargs):
        content = kwargs["payload"].get("content")
        if not content:
            raise BadRequestException("content is missing in the paylaod")
        await cls.update_trigger_limit(NotificationChannels.SLACK.value, agent_id, **kwargs)
        await SlackContentRepository.update_slack_template(
            slack_id=slack_id,
            to_update={"content": content, "updated_by": agent_id, "updated": current_utc_timestamp()})
        await GenericDataStoreManager.update_or_insert_data_store_entry(
            kwargs["payload"].get("event_id"), data, agent_id)

    @staticmethod
    async def get_slack_template_previews(content, data):
        if not content:
            raise BadRequestException("content is missing in the paylaod")
        try:
            return await render_slack_message(content, dict(data or {}))
        except BadRequestException:
            raise
        except Exception as error:
            raise BadRequestException("Could not fill the template: {}".format(error))


class CreateSlackEvent:

    @classmethod
    def prepare_event_actions(cls, data: Dict):
        return {NotificationChannels.SLACK.value: data.get(NotificationChannels.SLACK.value)}

    @classmethod
    async def get_data_for_event(cls, data: Dict, user_email: str, event_id: Optional[int] = None):
        content = data.get(Slack.CONTENT)
        if not content:
            raise RequiredParamsException(
                ErrorMessages.REQUIRED_FIELD.value.format(NotificationChannels.SLACK.value, Slack.CONTENT))
        if event_id and await SlackContentRepository.get_slack_content_from_event_id(event_id):
            raise BadRequestException(
                ErrorMessages.ACTION_ALREADY_ADDED_ERROR.value.format(NotificationChannels.SLACK.value))
        return {"content": content, "updated_by": user_email}

    @classmethod
    async def create_post_event_entry(cls, slack, event_id):
        await SlackContentRepository.create_slack_entry(slack={**slack, "event_id": event_id})
