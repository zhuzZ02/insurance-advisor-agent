class ApplicationError(Exception):
    """应用业务异常基类"""

    status_code: int = 500                # 默认状态码
    code: str = "APPLICATION_ERROR"       # 默认异常code
    message: str = "服务器内部错误"        # 默认异常提示

    def __init__(self, message: str | None = None):
        if message is not None:
            self.message = message
        super().__init__(self.message)


class NotFoundError(ApplicationError):
    status_code = 404
    code = "NOT_FOUND"


class ConflictError(ApplicationError):
    status_code = 409
    code = "CONFLICT"


class InvalidInputError(ApplicationError):
    status_code = 422
    code = "INVALID_INPUT"
