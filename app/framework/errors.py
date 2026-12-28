import logging

from sanic.exceptions import SanicException
from sanic.handlers import ErrorHandler
from tortoise import exceptions as orm

from app.framework.exceptions import BadRequestException, JsonDecodeException, NotFoundException
from app.framework.responses import send_error

logger = logging.getLogger()
# For the info lines: Sanic's logger writes them, the root logger is at WARNING.
request_logger = logging.getLogger("sanic.error")

# Database errors that come from what the caller sent.
CALLER_DB_ERRORS = (orm.FieldError, orm.ParamsError, orm.TransactionManagementError, orm.OperationalError,
                    orm.IntegrityError, orm.NoValuesFetched, orm.MultipleObjectsReturned, orm.DoesNotExist,
                    orm.IncompleteInstanceError, orm.ValidationError)
OTHER_DB_ERRORS = (orm.BaseORMException, orm.ConfigurationError, orm.DBConnectionError)


class JSONErrorHandler(ErrorHandler):
    """Answers every error with the error envelope."""

    def __init__(self, capture_exception=None):
        super().__init__()
        self._capture_exception = capture_exception or (lambda: None)

    def default(self, request, exception):
        name = exception.__class__.__name__
        if isinstance(exception, SanicException):
            logger.error("Handled exception %s for %s", name, request.path)
            self._capture_exception()
            return send_error(exception.args[0], exception.status_code)
        if isinstance(exception, (BadRequestException, JsonDecodeException, NotFoundException)):
            request_logger.info("Handled exception %s for %s", name, request.path)
            return send_error(exception.error, exception.status_code, exception.meta)
        if isinstance(exception, CALLER_DB_ERRORS + OTHER_DB_ERRORS):
            request_logger.info("Handled exception %s for %s", name, request.path)
            return send_error(str(exception), 400 if isinstance(exception, CALLER_DB_ERRORS) else 500)
        logger.error("Unhandled exception %s for %s", name, request.path, exc_info=exception)
        self._capture_exception()
        return send_error("Something went wrong", 500)
