"""
自定义业务异常类

所有业务异常统一继承 AppException，由全局 error handler 捕获后
返回结构化的 JSON 错误响应。

使用方式：
    from utils.exceptions import NotFoundError, ValidationError

    raise NotFoundError(ErrorCode.SESSION_NOT_FOUND, f"会话不存在: {sid}")
    raise ValidationError(ErrorCode.CONTENT_EMPTY, "消息内容不能为空")
"""

from utils.error_codes import ERROR_CODE_TABLE


class AppException(Exception):
    """
    业务异常基类

    Attributes:
        code: 业务错误码（如 40402），见 error_codes.py
        msg: 面向客户端的错误描述（不含敏感信息）
        http_status: HTTP 状态码
    """

    def __init__(self, code: int, msg: str, http_status: int = 400):
        self.code = code
        self.msg = msg
        self.http_status = http_status
        # 日志中自动附带 [CONSTANT_NAME] 前缀，方便开发者定位
        code_name = ERROR_CODE_TABLE.get(code, ("UNKNOWN",))[0]
        super().__init__(f"[{code_name}] {msg}")


# ── 认证异常 ──

class UnauthorizedError(AppException):
    """未登录或 token 无效 → 401"""

    def __init__(self, msg: str = "请先登录"):
        from utils.error_codes import ErrorCode
        super().__init__(code=ErrorCode.UNAUTHORIZED, msg=msg, http_status=401)


class TokenExpiredError(AppException):
    """token 过期 → 401"""

    def __init__(self, msg: str = "登录已过期，请重新登录"):
        from utils.error_codes import ErrorCode
        super().__init__(code=ErrorCode.TOKEN_EXPIRED, msg=msg, http_status=401)


# ── 权限异常 ──

class ForbiddenError(AppException):
    """无权限 → 403"""

    def __init__(self, msg: str = "没有权限"):
        from utils.error_codes import ErrorCode
        super().__init__(code=ErrorCode.FORBIDDEN, msg=msg, http_status=403)


# ── 资源不存在 ──

class NotFoundError(AppException):
    """通用资源不存在 → 404，子类可覆盖 code"""

    def __init__(self, code: int = None, msg: str = "资源不存在"):
        from utils.error_codes import ErrorCode
        super().__init__(
            code=code or ErrorCode.NOT_FOUND,
            msg=msg,
            http_status=404,
        )


# ── 参数校验异常 ──

class ValidationError(AppException):
    """通用参数校验失败 → 422"""

    def __init__(self, code: int = None, msg: str = "参数错误"):
        from utils.error_codes import ErrorCode
        super().__init__(
            code=code or ErrorCode.VALIDATION_ERROR,
            msg=msg,
            http_status=422,
        )


# ── 外部服务异常 ──

class LLMServiceError(AppException):
    """AI 服务不可用 → 503"""

    def __init__(self, msg: str = "AI 服务暂时不可用，请稍后重试"):
        from utils.error_codes import ErrorCode
        super().__init__(code=ErrorCode.LLM_SERVICE_ERROR, msg=msg, http_status=503)
