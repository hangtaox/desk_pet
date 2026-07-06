"""
JWT 认证测试脚本

测试内容：
1. 未带 token 请求 → 401
2. 带有效 token 请求 → 200
3. 带伪造 token 请求 → 401
4. 带过期 token 请求 → 401
5. 错误 Authorization 格式 → 401

使用方法:
    D:\anaconda3\envs\wechat\python.exe test_jwt_auth.py
"""

import sys
import time
import subprocess
import requests
import datetime
import jwt

# 与服务端相同的密钥
SECRET_KEY = 'your_secret_key'
BASE_URL = 'http://localhost:5000'

SERVER_PROCESS = None


def start_server():
    """启动 Flask 服务器"""
    global SERVER_PROCESS
    print("[测试] 启动 Flask 服务器...")
    SERVER_PROCESS = subprocess.Popen(
        [r"D:\anaconda3\envs\wechat\python.exe", "net_connect.py"],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    # 等待服务器启动
    for _ in range(20):
        try:
            requests.get(f"{BASE_URL}/api/diary/dates", timeout=1)
        except requests.ConnectionError:
            time.sleep(0.5)
        else:
            break
    print("[测试] 服务器已启动")


def stop_server():
    """停止 Flask 服务器"""
    global SERVER_PROCESS
    if SERVER_PROCESS:
        print("[测试] 停止 Flask 服务器...")
        SERVER_PROCESS.terminate()
        SERVER_PROCESS.wait(timeout=5)
        print("[测试] 服务器已停止")


def generate_valid_token(user_id=1):
    """生成有效 token"""
    payload = {
        "user_id": user_id,
        "exp": datetime.datetime.utcnow() + datetime.timedelta(hours=1),
        "iat": datetime.datetime.utcnow(),
    }
    return jwt.encode(payload, SECRET_KEY, algorithm="HS256")


def generate_expired_token(user_id=1):
    """生成已过期的 token"""
    payload = {
        "user_id": user_id,
        "exp": datetime.datetime.utcnow() - datetime.timedelta(hours=1),  # 1小时前过期
        "iat": datetime.datetime.utcnow() - datetime.timedelta(hours=2),
    }
    return jwt.encode(payload, SECRET_KEY, algorithm="HS256")


def generate_invalid_signature_token():
    """生成签名错误的 token（使用不同密钥）"""
    payload = {
        "user_id": 1,
        "exp": datetime.datetime.utcnow() + datetime.timedelta(hours=1),
        "iat": datetime.datetime.utcnow(),
    }
    return jwt.encode(payload, "wrong_secret_key", algorithm="HS256")


def test_no_token_returns_401():
    """测试1：不带 token 请求 → 401"""
    print("\n=== 测试1：不带 token 请求 → 401 ===")
    resp = requests.get(f"{BASE_URL}/api/diary/dates", params={"character_key": "yoimiya"})
    assert resp.status_code == 401, f"期望 401，实际 {resp.status_code}"
    assert resp.json()["code"] == 401, f"期望 code=401，实际 {resp.json()}"
    assert "请先登录" in resp.json()["msg"]
    print("[PASS] 通过：未带 token 返回 401，消息：" + resp.json()["msg"])


def test_valid_token_returns_200():
    """测试2：带有效 token 请求 → 200"""
    print("\n=== 测试2：带有效 token 请求 → 200 ===")
    token = generate_valid_token()
    resp = requests.get(
        f"{BASE_URL}/api/diary/dates",
        params={"character_key": "yoimiya"},
        headers={"Authorization": f"Bearer {token}"}
    )
    assert resp.status_code == 200, f"期望 200，实际 {resp.status_code}: {resp.text}"
    assert resp.json()["status"] == "success"
    print(f"[PASS] 通过：带有效 token 返回 200，日期列表：{resp.json().get('dates', [])}")


def test_wrong_bearer_format_returns_401():
    """测试3：错误 Authorization 格式 → 401"""
    print("\n=== 测试3：错误 Authorization 格式 → 401 ===")
    token = generate_valid_token()

    # 缺少 Bearer 前缀
    resp = requests.get(
        f"{BASE_URL}/api/diary/dates",
        params={"character_key": "yoimiya"},
        headers={"Authorization": token}
    )
    assert resp.status_code == 401, f"期望 401（缺少 Bearer），实际 {resp.status_code}"
    print(f"[PASS] 通过：缺少 Bearer 前缀返回 401，消息：" + resp.json()["msg"])


def test_expired_token_returns_401():
    """测试4：过期 token → 401"""
    print("\n=== 测试4：过期 token → 401 ===")
    token = generate_expired_token()
    resp = requests.get(
        f"{BASE_URL}/api/diary/dates",
        params={"character_key": "yoimiya"},
        headers={"Authorization": f"Bearer {token}"}
    )
    assert resp.status_code == 401, f"期望 401（过期），实际 {resp.status_code}"
    assert "个人认证过期" in resp.json()["msg"]
    print(f"[PASS] 通过：过期 token 返回 401，消息：" + resp.json()["msg"])


def test_invalid_signature_returns_401():
    """测试5：伪造 token（错误密钥）→ 401"""
    print("\n=== 测试5：伪造 token → 401 ===")
    token = generate_invalid_signature_token()
    resp = requests.get(
        f"{BASE_URL}/api/diary/dates",
        params={"character_key": "yoimiya"},
        headers={"Authorization": f"Bearer {token}"}
    )
    assert resp.status_code == 401, f"期望 401（无效签名），实际 {resp.status_code}"
    assert "个人认证无效" in resp.json()["msg"]
    print(f"[PASS] 通过：伪造 token 返回 401，消息：" + resp.json()["msg"])


def test_chat_endpoints_with_auth():
    """测试6：聊天端点 JWT 认证"""
    print("\n=== 测试6：聊天端点 JWT 认证 ===")
    token = generate_valid_token()

    # 测试 chat/sessions GET
    resp = requests.get(
        f"{BASE_URL}/api/chat/sessions",
        headers={"Authorization": f"Bearer {token}"}
    )
    assert resp.status_code == 200, f"GET chat/sessions 期望 200，实际 {resp.status_code}"
    print(f"[PASS] GET /api/chat/sessions → 200，{len(resp.json().get('sessions', []))} 个会话")

    # 测试 chat/sessions POST (创建新会话)
    resp = requests.post(
        f"{BASE_URL}/api/chat/sessions",
        json={"character_key": "yoimiya", "title": "测试会话"},
        headers={"Authorization": f"Bearer {token}"}
    )
    assert resp.status_code == 200, f"POST chat/sessions 期望 200，实际 {resp.status_code}"
    print(f"[PASS] POST /api/chat/sessions → 200，会话标题：{resp.json()['session']['title']}")


def test_activity_endpoints_with_auth():
    """测试7：活动/日记端点 JWT 认证"""
    print("\n=== 测试7：活动/日记端点 JWT 认证 ===")
    token = generate_valid_token()

    # 测试 diary/dates GET
    resp = requests.get(
        f"{BASE_URL}/api/diary/dates",
        params={"character_key": "yoimiya"},
        headers={"Authorization": f"Bearer {token}"}
    )
    assert resp.status_code == 200, f"期望 200，实际 {resp.status_code}"
    print(f"[PASS] GET /api/diary/dates → 200")

    # 测试 diary/by_date GET
    resp = requests.get(
        f"{BASE_URL}/api/diary/by_date",
        params={"character_key": "yoimiya"},
        headers={"Authorization": f"Bearer {token}"}
    )
    assert resp.status_code in (200, 404), f"期望 200/404，实际 {resp.status_code}"
    print(f"[PASS] GET /api/diary/by_date → {resp.status_code}")


def test_server_started():
    """快速测试：服务器是否已经在运行"""
    try:
        resp = requests.get(f"{BASE_URL}/api/diary/dates", params={"character_key": "yoimiya"}, timeout=2)
        # 应该返回 401（没带 token 但有 @require_auth）
        return resp.status_code == 401
    except requests.ConnectionError:
        return False


def main():
    print("=" * 60)
    print("JWT 认证模块测试")
    print("=" * 60)

    # 检查服务器是否已在运行
    server_already_running = test_server_started()

    if not server_already_running:
        start_server()
    else:
        print("[测试] 使用已在运行的服务器")

    try:
        test_no_token_returns_401()
        test_valid_token_returns_200()
        test_wrong_bearer_format_returns_401()
        test_expired_token_returns_401()
        test_invalid_signature_returns_401()
        test_chat_endpoints_with_auth()
        test_activity_endpoints_with_auth()

        print("\n" + "=" * 60)
        print("[PASS] 全部 7 项测试通过！JWT 认证工作正常。")
        print("=" * 60)

    except AssertionError as e:
        print(f"\n[FAIL] 测试失败: {e}")
        sys.exit(1)
    except Exception as e:
        print(f"\n[FAIL] 测试异常: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
    finally:
        if not server_already_running:
            stop_server()


if __name__ == '__main__':
    main()
