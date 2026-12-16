class AppError(Exception):
    """Base class for errors that map to an HTTP response."""

    status_code = 500
    message = "Internal server error"

    def __init__(self, message: str | None = None):
        self.message = message or self.message
        super().__init__(self.message)


class BadRequestError(AppError):
    status_code = 400
    message = "Bad request"


class PayloadTooLargeError(AppError):
    status_code = 413
    message = "Payload too large"


class UnsupportedMediaTypeError(AppError):
    status_code = 415
    message = "Unsupported media type"


class BadGatewayError(AppError):
    status_code = 502
    message = "Upstream service failed"


class ServiceUnavailableError(AppError):
    status_code = 503
    message = "Service unavailable"


class NotFoundError(AppError):
    status_code = 404
    message = "Not found"


class ConflictError(AppError):
    status_code = 409
    message = "Conflict"


class UnauthorizedError(AppError):
    status_code = 401
    message = "Not authenticated"
