import jwt
import datetime
from functools import wraps
from flask import request, jsonify

SECRET_KEY = 'your_secret_key'


def generate_token(user_id: int, remember_me: bool = False) -> dict:
    """签发 JWT"""
    expire_hours = 24 * 7 if remember_me else 24
    access_payload = {
        "user_id": user_id,
        "exp": datetime.datetime.utcnow() + datetime.timedelta(hours=expire_hours),
        "iat": datetime.datetime.utcnow(),
    }
    access_token = jwt.encode(access_payload, SECRET_KEY, algorithm="HS256")
    return {"access_token": access_token, "expires_in": expire_hours * 3600}


def verify_token(token: str):
    """验证 token，返回 (user_id, error) 元组"""
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=["HS256"])
        return (payload.get("user_id"), None)
    except jwt.ExpiredSignatureError:
        return (None, "个人认证过期")
    except jwt.InvalidTokenError:
        return (None, "个人认证无效")


def require_auth(f):
    """Flask 路由装饰器 — 需要登录才能访问"""
    @wraps(f)
    def decorated(*args, **kwargs):
        auth_header = request.headers.get("Authorization", "")
        if not auth_header.startswith("Bearer "):
            return jsonify({"code": 401, "msg": "请先登录"}), 401
        token = auth_header[7:]  # 去掉 "Bearer " 前缀
        user_id, error = verify_token(token)
        if user_id is None:
            msg = error if error else "登录已过期，请重新登录"
            return jsonify({"code": 401, "msg": msg}), 401
        # 把 user_id 注入到请求上下文中
        request.current_user_id = user_id
        return f(*args, **kwargs)
    return decorated
