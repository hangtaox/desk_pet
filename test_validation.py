"""
模块四：API 输入校验 — 自动化测试
使用方式：
    conda run -p D:/anaconda3/envs/wechat python test_validation.py
"""
import sys
import os
import threading
import time
import json
import requests

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from service.sql.sql_service import init_db
from service.auth.jwt_service import generate_token


def start_server(port=5681):
    """启动测试用 Flask 后端"""
    init_db()
    from net_connect import app
    t = threading.Thread(
        target=app.run,
        kwargs={'host': '127.0.0.1', 'port': port, 'debug': False, 'use_reloader': False},
        daemon=True
    )
    t.start()
    time.sleep(1)
    return t


def run_tests(port=5681):
    token = generate_token(1)['access_token']
    base = f'http://127.0.0.1:{port}'
    headers = {'Authorization': f'Bearer {token}'}

    tests = [
        # (描述, HTTP方法, 路径, 请求体(None=GET), 期望状态码)
        # ── POST /api/chat/send 校验 ──
        ("空 content 被拒绝",     "POST", "/api/chat/send",
         {"content": "", "character_key": "yoimiya"}, 422),
        ("缺少必填字段 content",  "POST", "/api/chat/send",
         {"character_key": "yoimiya"}, 422),
        ("非法角色被拒绝",        "POST", "/api/chat/send",
         {"content": "hi", "character_key": "superman"}, 422),
        ("超长 content 被拒绝",    "POST", "/api/chat/send",
         {"content": "a" * 3000, "character_key": "yoimiya"}, 422),
        ("纯空白 content 被拒绝",  "POST", "/api/chat/send",
         {"content": "   ", "character_key": "yoimiya"}, 422),
        ("负数 user_id 被拒绝",   "POST", "/api/chat/send",
         {"content": "hi", "character_key": "yoimiya", "session_id": -1}, 422),
        ("非 JSON body 返回400",  "POST", "/api/chat/send",
         "not_json_string", 400),

        # ── GET /api/diary/by_date 校验 ──
        ("query 缺少 character_key", "GET", "/api/diary/by_date", None, 422),
        ("query 非法日期格式",        "GET",
         "/api/diary/by_date?character_key=yoimiya&diary_date=2026-99-99", None, 422),

        # ── 正常请求应该通过 ──
        ("正常聊天请求返回 200",   "POST", "/api/chat/send",
         {"content": "你好", "character_key": "yoimiya"}, 200),
        ("正常 query 参数通过",    "GET",
         "/api/diary/by_date?character_key=yoimiya", None, [200, 404]),
        ("合法日期 query 通过",    "GET",
         "/api/diary/by_date?character_key=yoimiya&diary_date=2026-06-15", None, [200, 404]),

        # ── POST /api/chat/sessions 校验 ──
        ("创建会话缺少角色",       "POST", "/api/chat/sessions",
         {}, 422),
        ("创建会话非法角色",       "POST", "/api/chat/sessions",
         {"character_key": "batman"}, 422),

        # ── POST /api/generate_diary 校验 ──
        ("生成日记缺少角色",       "POST", "/api/generate_diary",
         {}, 422),
        ("生成日记非法日期格式",   "POST", "/api/generate_diary",
         {"character_key": "yoimiya", "diary_date": "bad-date"}, 422),
    ]

    passed = 0
    failed = 0

    for name, method, path, body, expected in tests:
        if method == "POST":
            if isinstance(body, str) and body == "not_json_string":
                r = requests.post(f'{base}{path}', data=body,
                    headers={**headers, 'Content-Type': 'text/plain'})
            else:
                r = requests.post(f'{base}{path}', json=body, headers=headers)
        else:
            r = requests.get(f'{base}{path}', headers=headers)

        exp_list = expected if isinstance(expected, list) else [expected]
        ok = r.status_code in exp_list

        if ok:
            passed += 1
            print(f"  ✅ {name} → {r.status_code}")
        else:
            failed += 1
            try:
                resp = json.dumps(r.json(), ensure_ascii=False)
            except Exception:
                resp = r.text[:100]
            print(f"  ❌ {name}: 期望 {expected}，实际 {r.status_code}")
            print(f"     响应: {resp}")

    print(f"\n{'='*50}")
    print(f"结果: {passed} 通过 / {failed} 失败 (共 {len(tests)} 项)")
    print(f"{'='*50}")

    return failed == 0


if __name__ == '__main__':
    port = 5681
    print("启动测试后端...")
    start_server(port)
    print("开始测试...\n")

    success = run_tests(port)
    sys.exit(0 if success else 1)
