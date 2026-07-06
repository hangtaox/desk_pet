"""
窥屏活动记录与日记生成服务
供桌面宠物应用调用
"""

import os
import requests
from datetime import datetime, date
from typing import Dict, List, Optional
from utils.token_storage import get_valid_token
from utils.logger import logger


class ActivityService:
    """窥屏活动记录服务"""

    def __init__(self, base_url: str = None):
        """
        初始化服务

        Args:
            base_url: 后端服务地址，优先级：参数 > 环境变量 DESK_PET_API_URL > config.json > localhost:5000
        """
        if base_url is None:
            base_url = os.environ.get('DESK_PET_API_URL')
        if base_url is None:
            from utils.config_loader import get_client_config
            base_url = get_client_config().get('api_url', 'http://localhost:5000')
        self.base_url = base_url.rstrip('/')
        self.record_endpoint = f"{self.base_url}/api/record_activity"
        self.diary_endpoint = f"{self.base_url}/api/generate_diary"
        self.diary_by_date_endpoint = f"{self.base_url}/api/diary/by_date"
        self.diary_dates_endpoint = f"{self.base_url}/api/diary/dates"

    @staticmethod
    def _auth_header() -> dict:
        """构造带 Bearer token 的请求头"""
        token = get_valid_token()
        if token:
            return {"Authorization": f"Bearer {token}"}
        return {}
    
    def record_activity(
        self,
        activity: str,
        active_time: int,
        user_id: Optional[int] = None,
        extra_data: Optional[Dict] = None
    ) -> bool:
        """
        记录用户活动
        
        Args:
            activity: 活动名称（如：浏览网页、使用IDE、看视频等）
            active_time: 活动持续时间（秒）
            user_id: 用户ID（可选）
            extra_data: 额外数据（可选）
            
        Returns:
            bool: 是否记录成功
        """
        try:
            data = {
                "activity": activity,
                "active_time": active_time,
                "start_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "user_id": user_id
            }
            
            if extra_data:
                data.update(extra_data)
            
            response = requests.post(
                self.record_endpoint,
                json=data,
                headers=self._auth_header(),
                timeout=5
            )
            
            if response.status_code == 200:
                logger.info(f"[ActivityService] 活动记录成功: {activity}")
                return True
            else:
                logger.warning(f"[ActivityService] 活动记录失败: {response.text}")
                return False
                
        except Exception as e:
            logger.error(f"[ActivityService] 记录活动异常: {e}")
            return False
    
    def generate_diary(
        self,
        character_key: str,
        user_id: Optional[int] = None,
        diary_date: Optional[str] = None
    ) -> Optional[Dict]:
        """
        生成/重新生成指定日期的日记

        Args:
            character_key: 角色标识（如：yoimiya）
            user_id: 用户ID（可选）
            diary_date: 日期字符串 YYYY-MM-DD（可选，默认今天）

        Returns:
            dict: 日记数据，包含id、content、diary_date等字段
            None: 生成失败或无活动记录
        """
        try:
            data = {
                "character_key": character_key,
                "user_id": user_id
            }
            if diary_date:
                data["diary_date"] = diary_date
            
            response = requests.post(
                self.diary_endpoint,
                json=data,
                headers=self._auth_header(),
                timeout=30  # LLM生成可能需要较长时间
            )
            
            if response.status_code == 200:
                result = response.json()
                if result.get("status") == "success":
                    logger.info(f"[ActivityService] 日记生成成功")
                    return result.get("diary")
                elif result.get("status") == "no_data":
                    logger.info(f"[ActivityService] 今天没有活动记录")
                    return None
                else:
                    logger.warning(f"[ActivityService] 日记生成失败: {result.get('message')}")
                    return None
            else:
                logger.warning(f"[ActivityService] 请求失败: {response.text}")
                return None
                
        except Exception as e:
            logger.error(f"[ActivityService] 生成日记异常: {e}")
            return None
    
    def get_diary_by_date(
        self,
        character_key: str,
        user_id: Optional[int] = None,
        diary_date: Optional[str] = None
    ) -> Optional[Dict]:
        """
        按日期查询日记

        Args:
            character_key: 角色标识
            user_id: 用户ID（可选）
            diary_date: 日期字符串 YYYY-MM-DD（可选，默认今天）

        Returns:
            dict: {"diary": {...}, "stale_info": {...}} 或 None
            stale_info 仅当天日记返回，历史日记为 None
        """
        try:
            params = {"character_key": character_key}
            if user_id:
                params["user_id"] = user_id
            if diary_date:
                params["diary_date"] = diary_date

            response = requests.get(
                self.diary_by_date_endpoint,
                params=params,
                headers=self._auth_header(),
                timeout=5
            )

            if response.status_code == 200:
                result = response.json()
                if result.get("status") == "success":
                    logger.info(f"[ActivityService] 查询到日记: {result.get('diary', {}).get('diary_date')}")
                    return result
                elif result.get("status") == "not_found":
                    logger.info(f"[ActivityService] 该日期没有日记")
                    return None
                else:
                    logger.warning(f"[ActivityService] 查询日记失败: {result.get('message')}")
                    return None
            else:
                logger.warning(f"[ActivityService] 请求失败: {response.text}")
                return None

        except Exception as e:
            logger.error(f"[ActivityService] 查询日记异常: {e}")
            return None

    def get_diary_dates(
        self,
        character_key: str,
        user_id: Optional[int] = None
    ) -> list:
        """
        获取用户所有有日记的日期列表（倒序，最新在前）

        Args:
            character_key: 角色标识
            user_id: 用户ID（可选）

        Returns:
            list[str]: 日期字符串列表，如 ["2026-06-03", "2026-06-01"]
        """
        try:
            params = {"character_key": character_key}
            if user_id:
                params["user_id"] = user_id

            response = requests.get(
                self.diary_dates_endpoint,
                params=params,
                headers=self._auth_header(),
                timeout=5
            )

            if response.status_code == 200:
                result = response.json()
                if result.get("status") == "success":
                    dates = result.get("dates", [])
                    logger.info(f"[ActivityService] 查询到 {len(dates)} 个日记日期")
                    return dates
            return []

        except Exception as e:
            logger.error(f"[ActivityService] 查询日记日期异常: {e}")
            return []

    def get_today_diary(
        self,
        character_key: str,
        user_id: Optional[int] = None
    ) -> Optional[Dict]:
        """
        查询今天的日记（兼容旧接口，内部委托给 get_diary_by_date）

        Args:
            character_key: 角色标识
            user_id: 用户ID（可选）

        Returns:
            dict: 日记数据 或 None
        """
        result = self.get_diary_by_date(character_key, user_id)
        if result:
            return result.get("diary")
        return None
    
    def get_today_activities_summary(self) -> str:
        """
        获取今天活动摘要（用于前端显示）
        
        Returns:
            str: 活动摘要文本
        """
        today = date.today().strftime("%Y-%m-%d")
        return f"今天是 {today}，已记录的活动将用于生成日记"


# 使用示例
if __name__ == "__main__":
    # 创建服务实例
    service = ActivityService()
    
    # 示例1：记录活动
    # service.record_activity(
    #     activity="使用VS Code编程",
    #     active_time=300,
    #     user_id=1
    # )
    
    # 示例2：生成日记
    # diary = service.generate_diary(
    #     character_key="yoimiya",
    #     user_id=1
    # )
    # if diary:
    #     print(f"日记内容：{diary['content']}")
    
    logger.info("ActivityService 测试模式")
    logger.info(f"服务地址: {service.base_url}")
