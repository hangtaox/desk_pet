"""
日记模块请求校验模型
"""
from pydantic import BaseModel, Field, field_validator
from typing import Optional
from datetime import date, datetime

# 复用 chat 模块的角色列表
from schemas.chat import VALID_CHARACTERS


class GenerateDiaryRequest(BaseModel):
    """生成日记的请求体"""
    character_key: str = Field(
        ...,
        description="角色标识"
    )
    diary_date: Optional[str] = Field(
        default=None,
        description="目标日期，格式 YYYY-MM-DD，默认今天"
    )

    @field_validator("character_key")
    @classmethod
    def character_exists(cls, v: str) -> str:
        if v not in VALID_CHARACTERS:
            raise ValueError(
                f"不支持的角色: {v}，可选: {', '.join(VALID_CHARACTERS)}"
            )
        return v

    @field_validator("diary_date")
    @classmethod
    def date_format_valid(cls, v: Optional[str]) -> Optional[str]:
        """校验日期格式 YYYY-MM-DD"""
        if v is None:
            return v
        try:
            datetime.strptime(v, "%Y-%m-%d")
        except ValueError:
            raise ValueError(f"日期格式错误: {v}，应为 YYYY-MM-DD")
        return v


class DiaryByDateQuery(BaseModel):
    """按日期查询日记的 query 参数"""
    character_key: str = Field(
        ...,
        description="角色标识"
    )
    diary_date: Optional[str] = Field(
        default=None,
        description="目标日期，格式 YYYY-MM-DD，默认今天"
    )

    @field_validator("character_key")
    @classmethod
    def character_exists(cls, v: str) -> str:
        if v not in VALID_CHARACTERS:
            raise ValueError(
                f"不支持的角色: {v}，可选: {', '.join(VALID_CHARACTERS)}"
            )
        return v

    @field_validator("diary_date")
    @classmethod
    def date_format_valid(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return v
        try:
            datetime.strptime(v, "%Y-%m-%d")
        except ValueError:
            raise ValueError(f"日期格式错误: {v}，应为 YYYY-MM-DD")
        return v
