from typing import Optional, Dict
from app.repositories.orm import ORMWrapper
from app.framework.exceptions import BadRequestException
from app.exceptions import NotFoundException
from app.models.notification_core_db import SlackContentDBModel
from app.models.notification_core import SlackContentModel
from app.constants.database_tables import DatabaseTables
from app.utilities import utils
from app.constants.constants import Event
from app.constants.slack import Slack


class SlackContentRepository:

    @classmethod
    async def create_slack_entry(cls, slack: Dict):
        row = await ORMWrapper.create(SlackContentDBModel, slack)
        if not row:
            raise BadRequestException("new slack content cannot be inserted")
        return row

    @classmethod
    async def get_slack_content_from_event_id(cls, event_id: int) -> SlackContentModel:
        rows = await ORMWrapper.get_by_filters(SlackContentDBModel, filters={"event_id": event_id})
        if rows:
            return SlackContentModel(await rows[0].to_dict())
        return None

    @classmethod
    async def update_slack_template(cls, slack_id: int, to_update: Dict):
        return await ORMWrapper.update_with_filters(
            None, SlackContentDBModel, to_update, where_clause={"id": slack_id})

    @classmethod
    async def get_slack_templates(cls, event_id: Optional[int] = None, query_params: Optional[Dict] = None):
        event_table = DatabaseTables.EVENT.value
        slack_table = DatabaseTables.SLACK_CONTENT.value
        query_params = query_params or {}
        start = utils.whole_number(query_params.get("start", Event.DEFAULT_OFFSET), "start")
        size = utils.whole_number(query_params.get("size", Event.DEFAULT_LIMIT), "size")
        columns = [f"{event_table}.{column}" for column in Event.COLUMNS] + [
            f"{slack_table}.{column}" for column in Slack.CONTENT_COLUMNS
        ]
        where, values = utils.query_filters(query_params, event_id)
        query = (
            f"SELECT {', '.join(columns)} FROM {event_table} "
            f"JOIN {slack_table} ON {event_table}.id = {slack_table}.event_id "
            f"WHERE {event_table}.is_deleted = False{where} "
            f"ORDER BY {event_table}.id DESC OFFSET {start} LIMIT {size}"
        )
        templates = await ORMWrapper.raw_sql(query, values)
        if not templates:
            raise NotFoundException("No Slack template found")
        return templates
