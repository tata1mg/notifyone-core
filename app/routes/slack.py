from sanic import Blueprint
from sanic.request import Request

from app.exceptions import RequiredParamsException
from app.framework.request import json_body
from app.framework.responses import send_response
from app.manager.slack_manager import SlackManager

slack_apis = Blueprint("SlackAPIs")


@slack_apis.route("/slack/template", methods=["PUT"], name="update_slack_template")
async def update_slack_template(request: Request):
    payload = json_body(request)
    if not payload.get("id"):
        raise RequiredParamsException("template id is missing in payload")
    if not payload.get("data"):
        raise RequiredParamsException("data is missing in payload")
    await SlackManager.update_slack_template(payload["id"], payload["data"], "temp@ns.com", payload=payload)
    return send_response({"message": "slack template has been updated sucessfully"})


@slack_apis.route("/slack/template/preview", methods=["POST"], name="preview_slack_template")
async def preview_slack_template(request: Request):
    payload = json_body(request)
    return send_response(await SlackManager.get_slack_template_previews(payload.get("content"), payload.get("data")))
