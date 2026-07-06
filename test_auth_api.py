"""
认证 API 测试 — 登录/注册 HTTP 接口

测试覆盖：
  1. 注册成功 → 200
  2. 注册重复用户名 → 422
  3. 注册密码太短 → 422
  4. 注册用户名空 → 422
  5. 登录成功 → 200 + 返回 token
  6. 登录密码错误 → 401
  7. 登录用户名不存在 → 401
  8. 登录缺少字段 → 422
"""
import pytest
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from net_connect import app
from service.sql.sql_service import init_db


@pytest.fixture(autouse=True)
def _init_db():
    """每次测试前确保数据库表已创建"""
    init_db()


@pytest.fixture
def client():
    """Flask 测试客户端"""
    app.config["TESTING"] = True
    app.config["PROPAGATE_EXCEPTIONS"] = False
    with app.test_client() as client:
        yield client


# ═══════════════════════════════════════════════════════════════
# 注册测试
# ═══════════════════════════════════════════════════════════════

def test_register_success(client):
    """正常注册 → 200"""
    resp = client.post("/api/register", json={
        "username": "test_auth_user",
        "password": "test123456",
        "email": "test_auth@test.com"
    })
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["code"] == 200
    assert data["msg"] == "注册成功"
    assert data["data"]["user"]["username"] == "test_auth_user"


def test_register_duplicate_username(client):
    """重复用户名 → 422"""
    # 第一次注册
    client.post("/api/register", json={
        "username": "test_dup",
        "password": "test123456"
    })
    # 第二次注册（重复）
    resp = client.post("/api/register", json={
        "username": "test_dup",
        "password": "test123456"
    })
    assert resp.status_code == 422
    data = resp.get_json()
    assert data["code"] == 42200
    assert "已被注册" in data["msg"]


def test_register_short_password(client):
    """密码太短 → 422"""
    resp = client.post("/api/register", json={
        "username": "test_short_pw",
        "password": "123"  # 不足 6 位
    })
    assert resp.status_code == 422
    data = resp.get_json()
    assert data["code"] == 42200


def test_register_empty_username(client):
    """用户名为空 → 422"""
    resp = client.post("/api/register", json={
        "username": "",
        "password": "test123456"
    })
    assert resp.status_code == 422
    data = resp.get_json()
    assert data["code"] == 42200


def test_register_missing_fields(client):
    """缺少必填字段 → 422"""
    resp = client.post("/api/register", json={
        "username": "someone"
        # 缺少 password
    })
    assert resp.status_code == 422


# ═══════════════════════════════════════════════════════════════
# 登录测试
# ═══════════════════════════════════════════════════════════════

@pytest.fixture
def _registered_user(client):
    """注册一个测试用户（fixture 依赖）"""
    client.post("/api/register", json={
        "username": "test_login_user",
        "password": "test123456",
        "email": "login_test@test.com"
    })


def test_login_success(client, _registered_user):
    """正常登录 → 200，返回 token"""
    resp = client.post("/api/login", json={
        "username": "test_login_user",
        "password": "test123456"
    })
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["code"] == 200
    assert data["msg"] == "登录成功"
    assert "access_token" in data["data"]
    assert data["data"]["user"]["username"] == "test_login_user"


def test_login_wrong_password(client, _registered_user):
    """密码错误 → 401"""
    resp = client.post("/api/login", json={
        "username": "test_login_user",
        "password": "wrong_password"
    })
    assert resp.status_code == 401
    data = resp.get_json()
    assert data["code"] == 40100
    assert "用户名或密码" in data["msg"]


def test_login_nonexistent_user(client):
    """用户不存在 → 401"""
    resp = client.post("/api/login", json={
        "username": "no_such_user_xyz",
        "password": "test123456"
    })
    assert resp.status_code == 401
    data = resp.get_json()
    assert data["code"] == 40100


def test_login_missing_fields(client):
    """缺少必填字段 → 422"""
    resp = client.post("/api/login", json={
        "username": "someone"
        # 缺少 password
    })
    assert resp.status_code == 422


def test_login_with_remember_me(client, _registered_user):
    """remember_me=true → 登录成功，返回 7 天 token"""
    resp = client.post("/api/login", json={
        "username": "test_login_user",
        "password": "test123456",
        "remember_me": True
    })
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["data"]["expires_in"] == 7 * 24 * 3600  # 7 天


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s"])
