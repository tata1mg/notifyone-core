from app.framework.exceptions import AppError, BadRequestException, NotFoundException

class ResourceNotFoundException(AppError):
    pass

class NoSendAddressFoundException(AppError):
    pass

class AppNotConfigured(AppError):
    pass
class ForbiddenException(BadRequestException):
    def __init__(
        self,
        error,
        status_code=403,
    ):
        super().__init__(error, status_code)
        
class UnAuthorizeException(BadRequestException):
    def __init__(
        self,
        error,
        status_code=401,
    ):
        super().__init__(error, status_code)
        
class ResourceConflictException(BadRequestException):
    pass

class RequiredParamsException(BadRequestException):
    pass

class InvalidParamsException(BadRequestException):
    pass

class ValidationError(BadRequestException):
    pass