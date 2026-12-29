from sanic.request import Request
from app.framework.request import json_body
from app.framework.responses import send_response
from sanic import Blueprint
from app.manager.email_manager import EmailManager
from app.exceptions import RequiredParamsException

email_apis = Blueprint("EmailAPIs")


@email_apis.route("/email/template", methods=["PUT"], name="update_email_template")
async def update_email_template(request: Request):
    payload = json_body(request)
    user_email = "admin@ns.com"
    email_template_id = payload.get("id")
    if not email_template_id:
        raise RequiredParamsException("template id is missing in payload")
    data = payload.get("data")
    result = await EmailManager.update_email_template(
        email_template_id, user_email, data, payload=payload
    )
    return send_response(result)

@email_apis.route(
    "/email/template/preview", methods=["POST"], name="preview email_template"
)
async def get_email_template_previews(request: Request):
    payload = json_body(request)
    user_email = "admin@ns.com"
    template_id = payload.get("id")
    if not template_id:
        raise RequiredParamsException("template id is missing in payload")
    subject, content, data = (
        payload.get("subject"),
        payload.get("content"),
        payload.get("data"),
    )
    result = await EmailManager.get_email_template_previews(
        subject, content, template_id, user_email, data
    )
    return send_response(result)

@email_apis.route(
    "/email/include/template", methods=["POST"], name="create_include_email_template"
)
async def create_include_email_template(request: Request):
    payload = json_body(request)
    user_email = "admin@ns.com"
    name, content, description, subject = (
        payload.get("name"),
        payload.get("content"),
        payload.get("description"),
        payload.get("subject"),
    )
    result = await EmailManager.include_email_template(
        name, content, description, subject, user_email
    )
    return send_response(result)


@email_apis.route("/email/include/template", methods=["GET"], name="get_include_email_templates")
async def get_include_email_templates(request: Request):
    return send_response(await EmailManager.get_components())


@email_apis.route(
    "/email/include/template/<template_id:int>", methods=["DELETE"], name="delete_include_email_template"
)
async def delete_include_email_template(request: Request, template_id: int):
    return send_response(await EmailManager.delete_component(template_id))
