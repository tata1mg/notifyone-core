import ast
from typing import Any, Awaitable, Dict, Tuple
import asyncio
import datetime
import json
import time
from contextlib import suppress
from concurrent import futures
import os
import re
import sys
import uuid
from app.framework.settings import CONFIG
from app.exceptions import RequiredParamsException
from app.framework.exceptions import BadRequestException
from app.constants.constants import Event
from .drivers import CustomJinjaEnvironment
from app.constants.constants import Action, TriggerLimit
from app.constants import NotificationChannels

def generate_uuid():
    return str(uuid.uuid4())

def json_dumps(data):
    return json.dumps(data)

def json_loads(data_str):
    return json.loads(data_str)

def max_int():
    return sys.maxsize

async def run_in_thread(func_to_call, *args, **kwargs):
    with futures.ThreadPoolExecutor(max_workers=1) as executor:
        job = executor.submit(func_to_call, *args, **kwargs)
        return await asyncio.wrap_future(job)

async def render_text(message, data):
    return await CustomJinjaEnvironment.render_text_async(message, data)

async def get_transformed_message_by_text(text: str, data: dict):
    message_body = await CustomJinjaEnvironment.render_text_async(text, data)
    return message_body

def dispatch_notification_request_common_payload(event_id, event_name, app_name, channel, notification_log_id) -> dict:
    return {
        'event_id': event_id,
        'event_name': event_name,
        'app_name': app_name,
        'notification_channel': channel,
        'notification_log_id': notification_log_id
    }


def current_utc_timestamp():
    return datetime.datetime.utcnow()


def epoch_to_str_date(epoch):
    return time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(epoch))


def current_epoch():
    return int(time.time()*1000)


def is_notification_allowed_for_email(email: str) -> bool:
    test_allowed_emails = CONFIG.get('TEST_ALLOWED_EMAILS') or list()
    if not is_testing_environment():
        return True

    for email in email.split(','):
        if email not in test_allowed_emails:
            return False
    return True

def is_notification_allowed_for_mobile(mobile: str):
    test_allowed_mobiles = CONFIG.get('TEST_ALLOWED_MOBILES') or list()
    if is_testing_environment() and mobile not in test_allowed_mobiles:
        return False
    return True

def is_testing_environment() -> bool:
    return 'TEST_ENVIRONMENT' in CONFIG and CONFIG['TEST_ENVIRONMENT'] is True

def validate_required_params(payload: dict, required_params: list):
    """
    This function is used to validate the required_param's existence in the payload.
    :param payload: dict containing different event's field.
    :param required_params: list of required params .
    :return: None
    """
    missing_parms = []
    for param in required_params:
        if not payload.get(str(param)):
            missing_parms.append(param)
    if missing_parms:
        raise RequiredParamsException(
            'Following params: {} missing in payload'.format(",".join(missing_parms)))


def get_event_unique_identifier(event_name: str, app_name: str) -> str:
    """
    This function is used to get unique identifier of any event across Notification service.
    :param event_name: name of the event
    :param app_name: source from which this event will be triggered.
    :return: unique_identifier
    """
    return Event.KEY_DELIMITER.join([event_name, app_name])

def get_email_content_path(unique_identifier: str) -> str:
    """
    This function is used to get sample email content for an event .
    :param unique_identifier: identifier of the event
    :return: path
    """
    return '/opt/1mg/lara_service/lara/template/' + unique_identifier + '.jade'

def is_email_valid(email: str):
    """
    This function is used to check if email is valid or not.
    :param email: email ID
    :return: True/False
    """
    email_format = re.compile(
        r"(^[-!#$%&'*+/=?^_`{}|~0-9A-Z]+(\.[-!#$%&'*+/=?^_`{}|~0-9A-Z]+)*"
        r'|^"([\001-\010\013\014\016-\037!#-\[\]-\177]|\\[\001-011\013\014\016-\177])*"'
        r')@(?:[A-Z0-9](?:[A-Z0-9-]{0,61}[A-Z0-9])?\.)+[A-Z]{2,10}\.?$',
        re.IGNORECASE)
    if email_format.match(email):
        return True
    return False         

def whole_number(value, name: str) -> int:
    """For the parts of a query that are written into it, such as OFFSET and LIMIT."""
    if not str(value).isdecimal():
        raise BadRequestException("{} must be a whole number".format(name))
    return int(value)


def query_filters(query_params: dict = None, event_id=None):
    """
    Conditions on the event for a raw query.
    :return: the SQL to append, and the values its $n placeholders stand for.
    """
    if event_id:
        return " and event.id = $1", [whole_number(event_id, "event_id")]
    where, values = "", []
    for column in ("app_name", "event_name"):
        value = (query_params or {}).get(column)
        if value:
            values.append(value)
            where += " and event.{} = ${}".format(column, len(values))
    return where, values


def get_default_actions() -> dict:
    """
    This function is used for getting deactivated actions Dict.
    :return: actions dict
    """
    # deactivating all event type at time of creation later it can be activated from CAD UI
    actions = {
        NotificationChannels.EMAIL.value: Action.OFF.value,
        NotificationChannels.SMS.value: Action.OFF.value,
        NotificationChannels.WHATSAPP.value: Action.OFF.value,
        NotificationChannels.PUSH.value: Action.OFF.value,
        NotificationChannels.SLACK.value: Action.OFF.value,
    }
    return actions

def get_default_trigger_limits() -> dict:
    """
    This function is used for getting default trigger limits Dict.
    :return: trigger limit dict
    """
    # making trigger limit of all event type 's to 1 as later it can be changes from CAD UI.
    trigger_limit = {
        NotificationChannels.EMAIL.value: TriggerLimit.SINGLE.value,
        NotificationChannels.SMS.value: TriggerLimit.SINGLE.value,
        NotificationChannels.WHATSAPP.value: TriggerLimit.SINGLE.value,
        NotificationChannels.PUSH.value: TriggerLimit.SINGLE.value,
        NotificationChannels.SLACK.value: TriggerLimit.SINGLE.value,
    }
    return trigger_limit

def current_epoch_in_millis():
    return int(time.time()*1000)

def check_format(value):
    if not re.match("^[a-zA-Z_]+$", value):
        raise RequiredParamsException("event name and app name should not contain any special character or any numerical value")

async def async_gather_dict(tasks: Dict[str, Awaitable[str]], **kwargs: Dict[str, Any]) -> Dict[str, str]:
    async def mark(key: str, coro: Awaitable[str]) -> Tuple[str, str]:
        return key, await coro

    return {
        key: result
        for key, result in await asyncio.gather(
            *(mark(key, coro) for key, coro in tasks.items()), **kwargs
        )
    }


def is_valid_python_expression(expression: str) -> bool:
    try:
        # Try to parse the expression
        ast.parse(expression, mode='eval')
        return True
    except (SyntaxError, ValueError):
        return False
