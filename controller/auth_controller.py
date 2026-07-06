"""
认证控制器 - 只处理UI交互和调度，不接触数据库
"""
from PyQt5.QtWidgets import QMessageBox
from service.log.log_service import LogService
from utils.token_storage import save_token


class AuthController:
    """登录/注册控制器"""
    
    def __init__(self, login_window, register_window):
        self.login_window = login_window
        self.register_window = register_window
        self.log_service = LogService()
        self.current_user = None
        
    def login(self):
        """
        处理登录按钮点击
        
        Returns:
            dict: 用户信息，失败返回None
        """
        # 1. 获取UI输入
        users_name = self.login_window.username_input.text()
        password = self.login_window.password_input.text()
        
        # 2. 输入验证
        if not users_name or not password:
            QMessageBox.warning(self.login_window, "警告", "用户名和密码不能为空")
            return None
        
        # 3. 调用Service层进行业务处理
        result = self.log_service.login(users_name, password)
        
        # 4. 处理结果并更新UI
        if result['success']:
            self.current_user = result['user']
            # 保存 JWT token 到本地
            token_data = result.get('token')
            if token_data:
                save_token(token_data)
            QMessageBox.information(self.login_window, "成功", "登录成功")
            return self.current_user
        else:
            QMessageBox.warning(self.login_window, "警告", result['error'])
            return None
    
    def register(self):
        """
        处理注册按钮点击
        
        Returns:
            bool: 是否注册成功
        """
        # 1. 获取UI输入
        users_name = self.register_window.username_input.text()
        password = self.register_window.password_input.text()
        email = self.register_window.email_input.text()
        
        # 2. 输入验证
        if not users_name or not password:
            QMessageBox.warning(self.register_window, "警告", "用户名和密码不能为空")
            return False
        
        # 3. 调用Service层进行业务处理
        result = self.log_service.register(users_name, password, email)
        
        # 4. 处理结果并更新UI
        if result['success']:
            QMessageBox.information(self.register_window, "成功", "注册成功")
            return True
        else:
            QMessageBox.warning(self.register_window, "警告", result['error'])
            return False
