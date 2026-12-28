"""The ID of the request being served, written in its log lines."""
import uuid
from contextvars import ContextVar

X_REQUEST_ID = "X-REQUEST-ID"

_request_id: ContextVar[str] = ContextVar("request_id", default=None)


def set_request_id(request):
    _request_id.set(request.headers.get(X_REQUEST_ID) or str(uuid.uuid4()))


def request_id():
    return _request_id.get()
