"""
认证模块请求校验模型
"""
from pydantic import BaseModel, Field, field_validator
from typing import Optional


class LoginRequest(BaseModel):
    """登录请求体"""
    username: str = Field(
        ...,
        min_length=2,
        max_length=50,
        description="用户名"
    )
    password: str = Field(
        ...,
        min_length=6,
        max_length=100,
        description="密码"
    )
    remember_me: bool = Field(
        default=False,
        description="是否记住登录（7天有效），默认24小时"
    )

    @field_validator("username")
    @classmethod
    def username_not_blank(cls, v: str) -> str:
        stripped = v.strip()
        if not stripped:
            raise ValueError("用户名不能为空")
        return stripped

    @field_validator("password")
    @classmethod
    def password_not_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("密码不能为空")
        return v


class RegisterRequest(BaseModel):
    """注册请求体"""
    username: str = Field(
        ...,
        min_length=2,
        max_length=50,
        description="用户名"
    )
    password: str = Field(
        ...,
        min_length=6,
        max_length=100,
        description="密码"
    )
    email: Optional[str] = Field(
        default=None,
        max_length=100,
        description="邮箱（可选）"
    )

    @field_validator("username")
    @classmethod
    def username_not_blank(cls, v: str) -> str:
        stripped = v.strip()
        if not stripped:
            raise ValueError("用户名不能为空")
        return stripped

    @field_validator("password")
    @classmethod
    def password_strength(cls, v: str) -> str:
        """密码强度校验：至少6位，不能纯空白"""
        stripped = v.strip()
        if not stripped:
            raise ValueError("密码不能为空")
        if len(stripped) < 6:
            raise ValueError("密码长度不能少于6位")
        return stripped

    @field_validator("email")
    @classmethod
    def email_valid(cls, v: Optional[str]) -> Optional[str]:
        """邮箱格式校验（可选字段）"""
        if v is None or v.strip() == "":
            return None
        v = v.strip()
        if "@" not in v or "." not in v.split("@")[-1]:
            raise ValueError("邮箱格式不正确")
        return v
