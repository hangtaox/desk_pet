"""
聊天控制器 - 连接UI和聊天后端服务
负责：管理会话、处理消息、通过 API 调用 LLM、更新 UI
"""
from PyQt5.QtCore import QObject, pyqtSignal, QThread

from service.chat.chat_service import ChatService


class ChatWorker(QThread):
    """后台线程：通过 HTTP API 发送消息并等待 AI 回复，避免阻塞 UI"""
    response_ready = pyqtSignal(str, str, int, int, int)  # (temp_id, ai_content, user_msg_id, ai_msg_id, session_id)
    error_occurred = pyqtSignal(str, str)                   # (temp_id, error_message)

    def __init__(self, temp_id, user_id, character_key, content, msg_type, session_id):
        super().__init__()
        self.temp_id = temp_id
        self.user_id = user_id
        self.character_key = character_key
        self.content = content
        self.msg_type = msg_type
        self.session_id = session_id  # None 表示自动创建新会话

    def run(self):
        try:
            chat_service = ChatService()
            result = chat_service.send_message(
                user_id=self.user_id,
                character_key=self.character_key,
                content=self.content,
                msg_type=self.msg_type,
                session_id=self.session_id
            )

            if result and result.get("status") == "success":
                user_msg = result.get("user_message", {})
                ai_msg = result.get("ai_message", {})
                new_session_id = result.get("session_id")
                self.response_ready.emit(
                    self.temp_id,
                    ai_msg.get("content", ""),
                    user_msg.get("id"),
                    ai_msg.get("id"),
                    new_session_id
                )
            else:
                error_msg = result.get("message", "API 返回空响应") if result else "请求失败"
                self.error_occurred.emit(self.temp_id, error_msg)

        except Exception as e:
            self.error_occurred.emit(self.temp_id, str(e))


class ChatController(QObject):
    """
    聊天控制器：连接 UI 和后端 API
    负责：
    1. 管理会话（创建、切换、删除）
    2. 接收用户消息，通过 API 发送到服务器
    3. 接收 AI 回复并通知 UI
    4. 加载历史消息
    """
    # 定义信号：用于通知 UI 更新
    ai_response_ready = pyqtSignal(str, str, int)     # (temp_id, response_content, ai_msg_id)
    ai_response_error = pyqtSignal(str, str)           # (temp_id, error_message)
    message_id_updated = pyqtSignal(str, int)           # (temp_id, real_msg_id) — 将 UI 中的临时 ID 更新为真实数据库 ID
    session_created = pyqtSignal(int, str)              # (session_id, title)

    def __init__(self, user_id=1):
        super().__init__()
        self.chat_service = ChatService()
        self.user_id = user_id
        self.current_session_id = None      # 当前会话 ID（服务器端的）
        self.current_character = "yoimiya"   # 默认角色

    def create_session(self, character_key, title=None):
        """通过 API 创建新会话"""
        result = self.chat_service.create_session(
            user_id=self.user_id,
            character_key=character_key,
            title=title
        )

        if result:
            self.current_session_id = result["id"]
            self.session_created.emit(result["id"], result.get("title", ""))
            return result
        return None

    def switch_session(self, session_id):
        """切换到指定会话（仅更新本地状态，不发起网络请求）"""
        self.current_session_id = session_id
        return True

    def get_user_sessions(self):
        """通过 API 获取用户的所有会话列表（用于左侧边栏显示）"""
        sessions = self.chat_service.get_sessions(user_id=self.user_id)
        return sessions

    def handle_user_message(self, text, mode, temp_id):
        """处理用户发送的消息"""
        # 启动后台线程调用服务器 API（保存消息 + LLM 生成回复）
        self.worker = ChatWorker(
            temp_id=temp_id,
            user_id=self.user_id,
            character_key=self.current_character,
            content=text,
            msg_type=mode.lower(),
            session_id=self.current_session_id
        )
        self.worker.response_ready.connect(self._on_chat_response)
        self.worker.error_occurred.connect(self._on_chat_error)
        self.worker.start()

    def _on_chat_response(self, temp_id, ai_content, user_msg_id, ai_msg_id, session_id):
        """服务器返回 AI 回复"""
        # 1. 更新当前会话 ID（自动创建新会话时）
        if session_id is not None:
            self.current_session_id = session_id

        # 2. 更新用户气泡的临时 ID
        self.message_id_updated.emit(temp_id, user_msg_id)

        # 3. 通知 UI 显示 AI 回复
        self.ai_response_ready.emit(temp_id, ai_content, ai_msg_id)

    def _on_chat_error(self, temp_id, error):
        """API 调用出错"""
        self.ai_response_error.emit(temp_id, error)

    def load_session_messages(self, session_id=None):
        """通过 API 加载指定会话的消息历史"""
        if session_id:
            self.current_session_id = session_id

        if not self.current_session_id:
            return []

        messages = self.chat_service.get_messages(session_id=self.current_session_id)
        return messages

    def delete_session(self, session_id):
        """通过 API 软删除会话"""
        result = self.chat_service.delete_session(session_id)
        if result:
            if self.current_session_id == session_id:
                self.current_session_id = None
            return True
        return False

    def delete_message(self, message_id):
        """通过 API 删除单条消息"""
        return self.chat_service.delete_message(message_id)

    def switch_character(self, character_key):
        """切换当前角色（会创建新会话）"""
        self.current_character = character_key
        self.create_session(character_key)
