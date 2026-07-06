"""
日期格式化工具函数
"""

from datetime import date


def format_date_display(date_str: str) -> str:
    """将 YYYY-MM-DD 格式化为 '2026年6月5日' 中文展示形式"""
    if not date_str:
        return ""
    try:
        d = date.fromisoformat(date_str)
        return f"{d.year}年{d.month}月{d.day}日"
    except (ValueError, TypeError):
        return date_str
