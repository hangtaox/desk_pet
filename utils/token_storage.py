import json
import os
import time
from pathlib import Path

# 【改动1】不要放在当前目录，放到用户目录下（避免权限问题，且不容易被误删）
def get_token_file_path():
    home_dir = Path.home()  # 获取用户主目录
    app_dir = home_dir / ".myapp_cache"  # 比如 C:/Users/你的名字/.myapp_cache/
    app_dir.mkdir(exist_ok=True)  # 如果目录不存在就创建
    return app_dir / "user_token.json"

TOKEN_FILE = get_token_file_path()

def save_token(token_data: dict):
    """保存 Token，顺便把当前时间也存进去（方便客户端判断过期）"""
    token_data["saved_at"] = time.time()  # 记录存下来的那一刻
    with open(TOKEN_FILE, "w") as f:
        json.dump(token_data, f)

def load_token() -> dict | None:
    if not os.path.exists(TOKEN_FILE):
        return None
    with open(TOKEN_FILE, "r") as f:
        return json.load(f)
    
def clear_token():
    if os.path.exists(TOKEN_FILE):
        os.remove(TOKEN_FILE)
def get_valid_token():
    """客户端真正调用的函数：读取 Token，如果过期了直接返回 None，省得发无效请求"""
    data = load_token()
    if not data:
        return None
    # 如果有过期时间（expires_in），判断是否快过期了（提前5分钟就不用，去刷新）
    expires_in = data.get("expires_in")
    saved_at = data.get("saved_at")
    if expires_in and saved_at:
        current_time = time.time()
        if current_time - saved_at > expires_in:
            clear_token()  # 本地过期了，直接删掉
            return None
    
    return data.get("access_token")