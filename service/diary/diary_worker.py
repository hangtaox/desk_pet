"""
日记相关的工作线程
将耗时的后端 API 调用放到子线程，避免阻塞主线程 UI
"""
from PyQt5.QtCore import QThread, pyqtSignal
from utils.logger import logger


class DiaryGenerationWorker(QThread):
    """在子线程中同步调用后端 API 生成日记，避免阻塞主线程 UI"""

    generation_finished = pyqtSignal(dict)
    generation_error = pyqtSignal(str)

    def __init__(self, diary_service, character_key, user_id):
        super().__init__()
        self.diary_service = diary_service
        self.character_key = character_key
        self.user_id = user_id

    def run(self):
        try:
            logger.info(f"[DiaryWorker] 开始生成日记...")
            diary = self.diary_service.generate_diary(
                character_key=self.character_key,
                user_id=self.user_id
            )
            if diary:
                logger.info(f"[DiaryWorker] 日记生成成功")
                self.generation_finished.emit(diary)
            else:
                self.generation_error.emit("今天还没有活动记录，快去使用电脑吧！")
        except Exception as e:
            logger.error(f"[DiaryWorker] 生成异常: {e}")
            self.generation_error.emit(str(e))


class DiaryQueryWorker(QThread):
    """在子线程中查询今日日记，避免主线程阻塞导致桌宠 GIF 卡顿"""

    query_finished = pyqtSignal(object)  # diary dict or None
    query_error = pyqtSignal(str)

    def __init__(self, diary_service, character_key, user_id):
        super().__init__()
        self.diary_service = diary_service
        self.character_key = character_key
        self.user_id = user_id

    def run(self):
        try:
            result = self.diary_service.query_diary(
                character_key=self.character_key,
                user_id=self.user_id
            )
            self.query_finished.emit(result)
        except Exception as e:
            logger.error(f"[DiaryQueryWorker] 查询异常: {e}")
            self.query_error.emit(str(e))
