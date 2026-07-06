"""
聊天服务 HTTP 客户端
供桌面宠物应用调用，封装所有聊天相关的 API 请求
"""
import os
import requests
from typing import Dict, List, Optional
from utils.token_storage import get_valid_token
from utils.logger import logger


class ChatService:
    """聊天服务 HTTP 客户端"""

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

    @staticmethod
    def _auth_header() -> dict:
        """构造带 Bearer token 的请求头"""
        token = get_valid_token()
        if token:
            return {"Authorization": f"Bearer {token}"}
        return {}

    # ==================== 消息发送 ====================

    def send_message(
        self,
        user_id: int,
        character_key: str,
        content: str,
        msg_type: str = "text",
        session_id: Optional[int] = None
    ) -> Optional[Dict]:
        """
        发送消息并获取 AI 回复（服务器端完成保存 + LLM 调用）

        Args:
            user_id: 用户 ID
            character_key: 角色标识
            content: 消息内容
            msg_type: 消息类型 (text/voice/image)
            session_id: 会话 ID，为 None 时自动创建新会话

        Returns:
            dict: {
                "session_id": int,
                "user_message": {...},
                "ai_message": {...}
            }
            None: 请求失败
        """
        try:
            data = {
                "user_id": user_id,
                "character_key": character_key,
                "content": content,
                "msg_type": msg_type
            }
            if session_id is not None:
                data["session_id"] = session_id

            response = requests.post(
                f"{self.base_url}/api/chat/send",
                json=data,
                headers=self._auth_header(),
                timeout=60  # LLM 生成可能需要较长时间
            )

            if response.status_code == 200:
                result = response.json()
                if result.get("status") == "success":
                    logger.info(f"[ChatService] 消息发送成功, session_id={result.get('session_id')}")
                    return result
                else:
                    logger.warning(f"[ChatService] 消息发送失败: {result.get('message')}")
                    return None
            else:
                logger.warning(f"[ChatService] 请求失败: {response.text}")
                return None

        except Exception as e:
            logger.error(f"[ChatService] 发送消息异常: {e}")
            return None

    # ==================== 会话管理 ====================

    def get_sessions(self, user_id: int) -> list:
        """
        获取用户的所有会话列表

        Args:
            user_id: 用户 ID

        Returns:
            list[dict]: 会话列表，按更新时间倒序
        """
        try:
            response = requests.get(
                f"{self.base_url}/api/chat/sessions",
                params={"user_id": user_id},
                headers=self._auth_header(),
                timeout=5
            )

            if response.status_code == 200:
                result = response.json()
                if result.get("status") == "success":
                    sessions = result.get("sessions", [])
                    logger.info(f"[ChatService] 查询到 {len(sessions)} 个会话")
                    return sessions
            return []

        except Exception as e:
            logger.error(f"[ChatService] 查询会话异常: {e}")
            return []

    def create_session(
        self,
        user_id: int,
        character_key: str,
        title: Optional[str] = None
    ) -> Optional[Dict]:
        """
        创建新会话

        Args:
            user_id: 用户 ID
            character_key: 角色标识
            title: 会话标题，为空时自动生成

        Returns:
            dict: 会话信息，或 None
        """
        try:
            data = {
                "user_id": user_id,
                "character_key": character_key
            }
            if title:
                data["title"] = title

            response = requests.post(
                f"{self.base_url}/api/chat/sessions",
                json=data,
                headers=self._auth_header(),
                timeout=5
            )

            if response.status_code == 200:
                result = response.json()
                if result.get("status") == "success":
                    logger.info(f"[ChatService] 会话创建成功, id={result['session']['id']}")
                    return result["session"]
            return None

        except Exception as e:
            logger.error(f"[ChatService] 创建会话异常: {e}")
            return None

    def delete_session(self, session_id: int) -> bool:
        """
        删除（软删除）会话

        Args:
            session_id: 会话 ID

        Returns:
            bool: 是否删除成功
        """
        try:
            response = requests.delete(
                f"{self.base_url}/api/chat/sessions/{session_id}",
                headers=self._auth_header(),
                timeout=5
            )

            if response.status_code == 200:
                logger.info(f"[ChatService] 会话删除成功, id={session_id}")
                return True
            return False

        except Exception as e:
            logger.error(f"[ChatService] 删除会话异常: {e}")
            return False

    # ==================== 消息管理 ====================

    def get_messages(self, session_id: int) -> list:
        """
        获取指定会话的所有消息（按时间正序）

        Args:
            session_id: 会话 ID

        Returns:
            list[dict]: 消息列表
        """
        try:
            response = requests.get(
                f"{self.base_url}/api/chat/sessions/{session_id}/messages",
                headers=self._auth_header(),
                timeout=5
            )

            if response.status_code == 200:
                result = response.json()
                if result.get("status") == "success":
                    messages = result.get("messages", [])
                    return messages
            return []

        except Exception as e:
            logger.error(f"[ChatService] 查询消息异常: {e}")
            return []

    def delete_message(self, message_id: int) -> bool:
        """
        删除单条消息

        Args:
            message_id: 消息 ID

        Returns:
            bool: 是否删除成功
        """
        try:
            response = requests.delete(
                f"{self.base_url}/api/chat/messages/{message_id}",
                headers=self._auth_header(),
                timeout=5
            )

            if response.status_code == 200:
                logger.info(f"[ChatService] 消息删除成功, id={message_id}")
                return True
            return False

        except Exception as e:
            logger.error(f"[ChatService] 删除消息异常: {e}")
            return False


# 使用示例
if __name__ == "__main__":
    service = ChatService()
    logger.info(f"ChatService 测试模式")
    logger.info(f"服务地址: {service.base_url}")

    # 测试：获取会话列表
    # sessions = service.get_sessions(user_id=1)
    # print(sessions)

    # 测试：发送消息
    # result = service.send_message(
    #     user_id=1,
    #     character_key="yoimiya",
    #     content="你好呀"
    # )
    # print(result)
