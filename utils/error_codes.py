"""
统一错误码体系

使用方式：
    from utils.error_codes import ErrorCode, ERROR_CODE_TABLE

    # 代码中使用命名常量
    raise NotFoundError(ErrorCode.SESSION_NOT_FOUND, "会话不存在: 99")

    # 调试时查询
    >>> ERROR_CODE_TABLE[40402]
    ('SESSION_NOT_FOUND', '聊天会话不存在')

编码规则：
    4xxxx = 客户端错误
        401xx = 认证
        403xx = 权限
        404xx = 资源不存在
        422xx = 参数校验
    5xxxx = 服务端错误
        500xx = 服务器内部
        503xx = 外部服务不可用
"""


class ErrorCode:
    """所有业务错误码的命名常量，代码中禁止使用裸数字"""

    # ── 认证 401xx ──
    UNAUTHORIZED = 40100          # 未登录，JWT token 缺失或无效
    TOKEN_EXPIRED = 40101         # token 已过期，需重新登录

    # ── 权限 403xx ──
    FORBIDDEN = 40300             # 无权限访问该资源

    # ── 资源不存在 404xx ──
    NOT_FOUND = 40400             # 通用：请求的资源/接口不存在
    CHARACTER_NOT_FOUND = 40401   # 角色不存在
    SESSION_NOT_FOUND = 40402     # 聊天会话不存在
    MESSAGE_NOT_FOUND = 40403     # 消息不存在
    DIARY_NOT_FOUND = 40404       # 指定日期没有日记

    # ── 参数校验 422xx ──
    VALIDATION_ERROR = 42200      # 通用：请求参数校验失败
    CONTENT_EMPTY = 42201         # 消息内容为空
    CONTENT_TOO_LONG = 42202      # 消息内容超过字数限制
    INVALID_CHARACTER = 42203     # 不支持的角色标识
    INVALID_DATE = 42204          # 日期格式错误

    # ── 服务端 500xx ──
    INTERNAL_ERROR = 50000        # 通用：服务器内部错误
    DATABASE_ERROR = 50001        # 数据库操作失败

    # ── 外部服务 503xx ──
    LLM_SERVICE_ERROR = 50300     # AI 服务不可用
    LLM_EMPTY_RESPONSE = 50301    # AI 返回空响应


# ── 错误码 → (常量名, 中文含义) 对照表 ──
# 调试时查询用，也是项目中错误码的唯一真相源（Single Source of Truth）

ERROR_CODE_TABLE: dict[int, tuple[str, str]] = {
    40100: ("UNAUTHORIZED", "未登录，JWT token 缺失或无效"),
    40101: ("TOKEN_EXPIRED", "token 已过期，需重新登录"),
    40300: ("FORBIDDEN", "无权限访问该资源"),
    40400: ("NOT_FOUND", "请求的资源/接口不存在"),
    40401: ("CHARACTER_NOT_FOUND", "角色不存在，请检查 character_key"),
    40402: ("SESSION_NOT_FOUND", "聊天会话不存在"),
    40403: ("MESSAGE_NOT_FOUND", "消息不存在"),
    40404: ("DIARY_NOT_FOUND", "指定日期没有日记"),
    42200: ("VALIDATION_ERROR", "请求参数校验失败"),
    42201: ("CONTENT_EMPTY", "消息内容不能为空"),
    42202: ("CONTENT_TOO_LONG", "消息内容超过字数限制（最大 2000 字）"),
    42203: ("INVALID_CHARACTER", "不支持的角色标识"),
    42204: ("INVALID_DATE", "日期格式错误，需为 YYYY-MM-DD"),
    50000: ("INTERNAL_ERROR", "服务器内部错误，请联系管理员"),
    50001: ("DATABASE_ERROR", "数据库操作失败"),
    50300: ("LLM_SERVICE_ERROR", "AI 服务暂时不可用，请稍后重试"),
    50301: ("LLM_EMPTY_RESPONSE", "AI 返回了空响应，可尝试重新发送"),
}
