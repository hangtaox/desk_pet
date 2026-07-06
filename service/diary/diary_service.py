"""
日记后端服务层
封装 ActivityService 调用，提供日记查询/生成/日期管理等业务逻辑
所有方法均为同步方法，设计在工作线程中调用，避免阻塞主线程 UI
"""
from datetime import date
from typing import Optional, Dict, List, Tuple

from service.sql.activity_service import ActivityService


class DiaryService:
    """日记业务服务 — 同步方法，设计在工作线程中调用"""

    def __init__(self):
        self.activity_service = ActivityService()

    # ═══════════════════════════════════════════════════════════════
    # 日记查询
    # ═══════════════════════════════════════════════════════════════

    def query_diary(
        self,
        character_key: str,
        user_id: Optional[int] = None,
        diary_date: Optional[str] = None
    ) -> Optional[Dict]:
        """按日期查询日记，返回 {diary, stale_info} 或 None"""
        return self.activity_service.get_diary_by_date(
            character_key=character_key,
            user_id=user_id,
            diary_date=diary_date
        )

    # ═══════════════════════════════════════════════════════════════
    # 日记生成
    # ═══════════════════════════════════════════════════════════════

    def generate_diary(
        self,
        character_key: str,
        user_id: Optional[int] = None,
        diary_date: Optional[str] = None
    ) -> Optional[Dict]:
        """生成/重新生成指定日期的日记，返回 diary dict 或 None（无活动记录时）"""
        return self.activity_service.generate_diary(
            character_key=character_key,
            user_id=user_id,
            diary_date=diary_date
        )

    # ═══════════════════════════════════════════════════════════════
    # 日期列表管理
    # ═══════════════════════════════════════════════════════════════

    def get_available_dates(
        self,
        character_key: str,
        user_id: Optional[int] = None
    ) -> List[str]:
        """获取有日记的日期列表，始终包含今天（即使今天还没有日记）"""
        dates = self.activity_service.get_diary_dates(
            character_key=character_key,
            user_id=user_id
        )
        today_str = date.today().strftime("%Y-%m-%d")
        if today_str not in dates:
            dates.insert(0, today_str)
        return dates

    # ═══════════════════════════════════════════════════════════════
    # 工具栏函数
    # ═══════════════════════════════════════════════════════════════

    @staticmethod
    def get_date_nav_availability(
        current_date: Optional[str],
        available_dates: List[str]
    ) -> Tuple[bool, bool]:
        """根据当前日期和可用日期列表，计算左/右导航箭头是否可用

        Returns:
            (has_prev: bool, has_next: bool)
        """
        if not current_date or not available_dates:
            return False, False

        dates = sorted(available_dates)
        try:
            idx = dates.index(current_date)
        except ValueError:
            return False, False

        has_prev = idx > 0
        has_next = idx < len(dates) - 1
        return has_prev, has_next
