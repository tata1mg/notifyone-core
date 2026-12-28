"""Errors that are turned into the error response. See app/framework/errors.py."""


class AppError(Exception):
    status_code = 500
    # Sentry's Sanic integration skips quiet errors. Without this, every rejected request is sent to Sentry.
    quiet = True

    def __init__(self, error, status_code: int = None, meta: dict = None):
        super().__init__(error)
        self.error = error
        self.status_code = status_code or self.status_code
        self.meta = meta


class BadRequestException(AppError):
    status_code = 400


class NotFoundException(AppError):
    status_code = 404


class JsonDecodeException(AppError):
    # Answered with a 500, as it always has been.
    status_code = 500


class HTTPRequestException(AppError):
    """Another service could not be reached, or did not answer with JSON."""
    status_code = 500
