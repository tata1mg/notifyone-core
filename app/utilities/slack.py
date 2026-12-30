import json

from app.framework.exceptions import BadRequestException
from app.utilities.drivers import CustomJinjaEnvironment


async def render_slack_message(template: str, data: dict) -> str:
    """
    A template is the message text, or a JSON object for blocks. In a JSON template each text is filled in
    on its own, so that a quote or a new line in the data cannot break the JSON.
    """
    try:
        content = json.loads(template)
    except ValueError:
        content = None
    if isinstance(content, dict):
        return json.dumps(await _render_texts(content, data))
    message = await CustomJinjaEnvironment.render_text_async(template, data)
    if template.lstrip().startswith('{"'):
        try:
            json.loads(message)
        except ValueError:
            raise BadRequestException("The template does not give valid JSON. Use {{ value | tojson }} for values")
    return message


async def _render_texts(value, data: dict):
    if isinstance(value, str):
        return await CustomJinjaEnvironment.render_text_async(value, data)
    if isinstance(value, list):
        return [await _render_texts(item, data) for item in value]
    if isinstance(value, dict):
        return {key: await _render_texts(item, data) for key, item in value.items()}
    return value
