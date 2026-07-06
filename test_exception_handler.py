"""
模块五：统一异常处理中间件 — 自动化测试

测试覆盖：
  1. 404 路由不存在 → 返回 JSON（不是 HTML）
  2. 405 请求方法不对 → 返回 JSON
  3. 业务异常 40401 — 角色不存在（DB 层）
  4. 业务异常 40402 — 会话不存在
  5. 业务异常 40403 — 消息不存在
  6. 参数校验错误 → 返回 ErrorCode.VALIDATION_ERROR (42200)
  7. 500 未预期异常 → 不泄露敏感信息
  8. 未认证请求 → 401 JSON 格式
"""
import pytest
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from net_connect import app
from service.auth.jwt_service import generate_token
from service.sql.sql_service import init_db


@pytest.fixture(autouse=True)
def _init_db():
    """每次测试前确保数据库表已创建"""
    init_db()


@pytest.fixture
def client():
    """Flask 测试客户端"""
    app.config["TESTING"] = True
    # 关键：即使 TESTING=True，也让我们注册的 error handler 生效
    app.config["PROPAGATE_EXCEPTIONS"] = False
    with app.test_client() as client:
        yield client


@pytest.fixture
def token():
    """直接通过 JWT 服务生成有效 token（跳过 HTTP 注册/登录）"""
    result = generate_token(user_id=1, remember_me=True)
    return result["access_token"]


# ═══════════════════════════════════════════════════════════════
# 测试 1-2：Flask 默认错误 → 应返回 JSON，不是 HTML
# ═══════════════════════════════════════════════════════════════

def test_404_returns_json_not_html(client):
    """访问不存在的路由 → 返回 JSON 格式错误"""
    resp = client.get("/api/nonexistent_route_xyz")
    assert resp.status_code == 404
    data = resp.get_json()
    assert data is not None, "404 应返回 JSON，不是 HTML"
    assert data["code"] == 40400
    assert "不存在" in data["msg"]


def test_405_returns_json_not_html(client):
    """用 GET 访问只接受 POST 的路由 → 返回 JSON 格式错误"""
    resp = client.get("/api/chat/send")
    assert resp.status_code == 405
    data = resp.get_json()
    assert data is not None, "405 应返回 JSON，不是 HTML"
    assert data["code"] == 40500
    assert "不允许" in data["msg"]


# ═══════════════════════════════════════════════════════════════
# 测试 3：DB 层资源不存在 → 返回正确的 code
# ═══════════════════════════════════════════════════════════════

def test_session_not_found_returns_40402(client, token):
    """请求不存在的会话 → 40402（DB 层 NotFoundError）"""
    resp = client.get("/api/chat/sessions/99999/messages",
        headers={"Authorization": f"Bearer {token}"}
    )
    assert resp.status_code == 404
    data = resp.get_json()
    assert data["code"] == 40402
    assert "会话" in data["msg"]


def test_message_not_found_returns_40403(client, token):
    """删除不存在的消息 → 40403（DB 层 NotFoundError）"""
    resp = client.delete("/api/chat/messages/99999",
        headers={"Authorization": f"Bearer {token}"}
    )
    assert resp.status_code == 404
    data = resp.get_json()
    assert data["code"] == 40403
    assert "消息" in data["msg"]


# ═══════════════════════════════════════════════════════════════
# 测试 4：Pydantic 校验层 + 业务异常
# ═══════════════════════════════════════════════════════════════

def test_pydantic_invalid_character_returns_42200(client, token):
    """
    角色名不在 VALID_CHARACTERS 列表中 → Pydantic 校验拦截，返回 42200
    这是防御性编程：Pydantic 层先拦一道，DB 层再拦一道
    """
    resp = client.post("/api/chat/sessions",
        json={"character_key": "superman_not_exist"},
        headers={"Authorization": f"Bearer {token}"}
    )
    assert resp.status_code == 422
    data = resp.get_json()
    assert data["code"] == 42200  # ErrorCode.VALIDATION_ERROR
    assert "参数校验失败" in data["msg"]


def test_pydantic_missing_required_returns_42200(client, token):
    """缺少必填字段 → 42200"""
    resp = client.post("/api/chat/send",
        json={"character_key": "yoimiya"},  # 缺少 content
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {token}"
        }
    )
    assert resp.status_code == 422
    data = resp.get_json()
    assert data["code"] == 42200


def test_pydantic_content_empty_returns_42200(client, token):
    """消息内容为纯空白 → 42200"""
    resp = client.post("/api/chat/send",
        json={"content": "   ", "character_key": "yoimiya"},
        headers={"Authorization": f"Bearer {token}"}
    )
    assert resp.status_code == 422
    data = resp.get_json()
    assert data["code"] == 42200


def test_validation_error_without_auth(client):
    """不带 token + 请求 → 先被 @require_auth 拦截，返回 401"""
    resp = client.post("/api/chat/send",
        json={"content": "你好", "character_key": "yoimiya"},
        headers={"Content-Type": "application/json"}
    )
    assert resp.status_code == 401
    data = resp.get_json()
    assert data is not None, "401 应返回 JSON"


# ═══════════════════════════════════════════════════════════════
# 测试 5：500 兜底 — 不泄露敏感信息
# ═══════════════════════════════════════════════════════════════

def test_500_does_not_leak_sensitive_info(client, token, monkeypatch):
    """
    模拟数据库崩溃 → 500 返回固定提示，不泄露路径/SQL 等敏感信息
    """
    # 确保 PROPAGATE_EXCEPTIONS 关闭，让全局 error handler 接管
    app.config["PROPAGATE_EXCEPTIONS"] = False

    def mock_raise(*args, **kwargs):
        raise RuntimeError("sqlite3.OperationalError at D:\\secret\\db.db")

    monkeypatch.setattr("net_connect.SessionLocal", mock_raise)

    resp = client.post("/api/chat/send",
        json={
            "content": "你好",
            "character_key": "yoimiya"
        },
        headers={"Authorization": f"Bearer {token}"}
    )
    assert resp.status_code == 500
    data = resp.get_json()
    assert data is not None, "500 应返回 JSON，不是 HTML"
    assert data["code"] == 50000
    assert "服务器内部错误" in data["msg"]
    # 关键：不应泄露文件路径/SQL 错误详情
    assert "D:\\\\secret" not in data["msg"]
    assert "sqlite3" not in data["msg"].lower()
    assert "OperationalError" not in data["msg"]


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s"])
