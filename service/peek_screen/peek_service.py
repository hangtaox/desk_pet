"""
窥屏服务 - 纯业务逻辑，不接触UI
"""
import threading
import time
from datetime import datetime
from service.sql.activity_service import ActivityService
from utils.logger import logger


class PeekService:
    """窥屏记录服务"""
    
    def __init__(self, user_id=None):
        self.user_id = user_id
        self.activity_service = ActivityService()
        self.peek_thread = None
        self.is_peeking = False
        
    def start(self):
        """启动窥屏记录"""
        if self.is_peeking:
            logger.warning("[PeekService] 窥屏已在运行中")
            return
        
        self.is_peeking = True
        self.peek_thread = threading.Thread(target=self._peek_loop, daemon=True)
        self.peek_thread.start()
        logger.info(f"[PeekService] 窥屏已启动 (用户ID: {self.user_id})")
    
    def stop(self):
        """停止窥屏记录"""
        self.is_peeking = False
        if self.peek_thread:
            self.peek_thread.join(timeout=2)
        logger.info("[PeekService] 窥屏已停止")
    
    def _peek_loop(self):
        """窥屏循环"""
        try:
            import pygetwindow as gw
        except ImportError:
            logger.error("[PeekService] 错误：需要安装 pygetwindow")
            return
        
        last_window = self._get_active_window()
        start_time = time.time()
        
        while self.is_peeking:
            time.sleep(5)  # 每5秒检查一次
            
            current_window = self._get_active_window()
            if current_window != last_window:
                # 活动切换，记录上一个活动
                duration = int(time.time() - start_time)
                
                if self.user_id:
                    self._record_activity(last_window, duration)
                
                # 更新状态
                last_window = current_window
                start_time = time.time()
    
    def _get_active_window(self):
        """获取当前活动窗口标题"""
        try:
            import pygetwindow as gw
            active_window = gw.getActiveWindow()
            if active_window and active_window.title:
                return active_window.title
            return "正在发呆或看着桌面"
        except Exception as e:
            logger.error(f"[PeekService] 获取窗口失败: {e}")
            return "未知状态"
    
    def _record_activity(self, activity_name, duration):
        """记录活动到后端"""
        success = self.activity_service.record_activity(
            activity=activity_name,
            active_time=duration,
            user_id=self.user_id
        )
        if success:
            logger.info(f"[PeekService] 记录活动: {activity_name} ({duration}秒)")
    
    def set_user(self, user_id):
        """设置当前用户"""
        self.user_id = user_id
        logger.info(f"[PeekService] 用户已切换: {user_id}")
