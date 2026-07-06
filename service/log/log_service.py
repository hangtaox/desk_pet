"""
登录/注册服务 - HTTP 客户端
通过 Flask API 进行认证，不再直接操作数据库

接口与之前完全兼容（auth_controller.py 无需改动）
"""
import os
import requests
from utils.logger import logger


class LogService:
    """用户认证 HTTP 客户端"""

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
        self.login_endpoint = f"{self.base_url}/api/login"
        self.register_endpoint = f"{self.base_url}/api/register"

    def login(self, users_name: str, password: str, remember_me: bool = False) -> dict:
        """
        用户登录 — 通过 HTTP API

        Args:
            users_name: 用户名
            password: 密码
            remember_me: 是否记住登录（token 7 天有效，否则 24 小时）

        Returns:
            dict: {'success': True, 'user': {...}, 'token': {...}}
                  或 {'success': False, 'error': '...'}
        """
        try:
            resp = requests.post(
                self.login_endpoint,
                json={
                    "username": users_name,
                    "password": password,
                    "remember_me": remember_me
                },
                timeout=10
            )
            data = resp.json()

            if resp.status_code == 200 and data.get("code") == 200:
                return {
                    'success': True,
                    'user': data["data"]["user"],
                    'token': {
                        "access_token": data["data"]["access_token"],
                        "expires_in": data["data"]["expires_in"]
                    }
                }
            else:
                return {
                    'success': False,
                    'error': data.get("msg", "登录失败")
                }

        except requests.exceptions.ConnectionError:
            logger.error("[LogService] 无法连接到后端服务")
            return {'success': False, 'error': '无法连接到服务器，请确认后端已启动'}
        except Exception as e:
            logger.error(f"[LogService] 登录请求异常: {e}")
            return {'success': False, 'error': f'登录失败: {str(e)}'}

    def register(self, users_name: str, password: str, email: str = None) -> dict:
        """
        用户注册 — 通过 HTTP API

        Args:
            users_name: 用户名
            password: 密码
            email: 邮箱（可选）

        Returns:
            dict: {'success': True} 或 {'success': False, 'error': '...'}
        """
        try:
            resp = requests.post(
                self.register_endpoint,
                json={
                    "username": users_name,
                    "password": password,
                    "email": email
                },
                timeout=10
            )
            data = resp.json()

            if resp.status_code == 200 and data.get("code") == 200:
                return {'success': True}
            else:
                return {
                    'success': False,
                    'error': data.get("msg", "注册失败")
                }

        except requests.exceptions.ConnectionError:
            logger.error("[LogService] 无法连接到后端服务")
            return {'success': False, 'error': '无法连接到服务器，请确认后端已启动'}
        except Exception as e:
            logger.error(f"[LogService] 注册请求异常: {e}")
            return {'success': False, 'error': f'注册失败: {str(e)}'}
