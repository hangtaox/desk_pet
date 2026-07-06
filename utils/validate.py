"""
请求参数校验装饰器
为 Flask 路由提供 Pydantic 自动校验能力

用法：
    # JSON Body 校验
    @app.route("/api/chat/send", methods=["POST"])
    @validate_body(SendMessageRequest)
    def chat_send():
        data = request.validated_data  # Pydantic 对象，已校验
        content = data.content         # 属性访问，保证合法

    # Query 参数校验
    @app.route("/api/diary/by_date", methods=["GET"])
    @validate_query(DiaryByDateQuery)
    def get_diary():
        data = request.validated_data
"""
from functools import wraps
from flask import request, jsonify
from pydantic import ValidationError
from utils.error_codes import ErrorCode


def validate_body(schema_cls):
    """
    校验请求体（request.get_json()）的装饰器

    Args:
        schema_cls: Pydantic BaseModel 子类

    校验通过：request.validated_data  = schema 实例
    校验失败：返回 422 + 详细错误信息
    JSON 缺失：返回 400
    """
    def decorator(f):
        @wraps(f)
        def wrapper(*args, **kwargs):
            data = request.get_json(silent=True)
            if data is None:
                return jsonify({
                    "code": ErrorCode.VALIDATION_ERROR,
                    "msg": "请求体必须是 JSON 格式"
                }), 422

            try:
                validated = schema_cls(**data)
                request.validated_data = validated
            except ValidationError as e:
                errors = []
                for err in e.errors():
                    errors.append({
                        "field": ".".join(str(loc) for loc in err["loc"]),
                        "msg": err["msg"]
                    })
                return jsonify({
                    "code": ErrorCode.VALIDATION_ERROR,
                    "msg": "参数校验失败",
                    "detail": errors
                }), 422

            return f(*args, **kwargs)
        return wrapper
    return decorator


def validate_query(schema_cls):
    """
    校验 URL query 参数（request.args）的装饰器

    与 validate_body 的区别：
    - 输入来源是 request.args（URL ?key=value），而不是 JSON body
    - request.args 的值全是字符串，Pydantic 会自动做类型转换
      （如 "1" → 1, "true" → True）

    Args:
        schema_cls: Pydantic BaseModel 子类
    """
    def decorator(f):
        @wraps(f)
        def wrapper(*args, **kwargs):
            # request.args 是 MultiDict，转成普通 dict
            params = {k: v for k, v in request.args.items()}

            try:
                validated = schema_cls(**params)
                request.validated_data = validated
            except ValidationError as e:
                errors = []
                for err in e.errors():
                    errors.append({
                        "field": ".".join(str(loc) for loc in err["loc"]),
                        "msg": err["msg"]
                    })
                return jsonify({
                    "code": ErrorCode.VALIDATION_ERROR,
                    "msg": "参数校验失败",
                    "detail": errors
                }), 422

            return f(*args, **kwargs)
        return wrapper
    return decorator
