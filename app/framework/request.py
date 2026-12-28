"""Reading what a request carries."""
from app.framework.exceptions import JsonDecodeException


def json_body(request):
    if request.json is None:
        raise JsonDecodeException("Invalid Request")
    return request.json


def query_params(request) -> dict:
    """Query and path parameters. A key written as name[] gives the list of its values."""
    params = {}
    for key, values in request.args.items():
        params[key.replace("[]", "")] = values if "[]" in key else values[0]
    params.update(request.match_info)
    return params
