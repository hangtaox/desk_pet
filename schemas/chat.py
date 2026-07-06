"""
聊天模块请求校验模型
"""
from pydantic import BaseModel, Field, field_validator
from typing import Optional


# 有效角色列表（与 character_prompts.yaml 中定义的角色保持一致）
VALID_CHARACTERS = ["yoimiya", "nahida", "paimeng"]


class SendMessageRequest(BaseModel):
    """发送聊天消息的请求体"""
    content: str = Field(
        ...,
        min_length=1,
        max_length=2000,
        description="消息内容"
    )
    character_key: str = Field(
        ...,
        description="角色标识"
    )
    msg_type: str = Field(
        default="text",
        description="消息类型"
    )
    session_id: Optional[int] = Field(
        default=None,
        gt=0,
        description="会话ID，为空则新建会话"
    )

    @field_validator("content")
    @classmethod
    def content_not_blank(cls, v: str) -> str:
        """content 不能是纯空白字符串"""
        stripped = v.strip()
        if not stripped:
            raise ValueError("消息内容不能为空白")
        return stripped

    @field_validator("character_key")
    @classmethod
    def character_exists(cls, v: str) -> str:
        """character_key 必须在已知角色列表中"""
        if v not in VALID_CHARACTERS:
            raise ValueError(
                f"不支持的角色: {v}，可选: {', '.join(VALID_CHARACTERS)}"
            )
        return v


class CreateSessionRequest(BaseModel):
    """创建聊天会话的请求体"""
    character_key: str = Field(
        ...,
        description="角色标识"
    )
    title: Optional[str] = Field(
        default=None,
        max_length=100,
        description="会话标题，为空则自动生成"
    )

    @field_validator("character_key")
    @classmethod
    def character_exists(cls, v: str) -> str:
        if v not in VALID_CHARACTERS:
            raise ValueError(
                f"不支持的角色: {v}，可选: {', '.join(VALID_CHARACTERS)}"
            )
        return v
