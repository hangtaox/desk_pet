#!/usr/bin/env python3
"""
Desk Pet - 本地后端测试入口（从 App 窗口开始）

与 main.py 的区别：
  - 后端使用本地 Flask + SQLite（不连远程服务器 8.134.134.57）
  - 启动时自动在后台拉起 Flask，设置环境变量指向 127.0.0.1:5000
  - 其余流程与 main.py 完全一致：登录 → 桌宠主界面 → 聊天/日记/设置

与 main_test.py（已删除）的区别：
  - main_test 跳过登录直接打开聊天窗口，仅测语音对话
  - main_local 走完整的 AppController 流程，适合全功能本地联调

用法：
    conda run -p D:/anaconda3/envs/wechat python main_local.py
"""

import sys
import os
import threading
import time
from utils.logger import logger

# ═══════════════════════════════════════════════════════════
# 设置环境变量：让所有 Service 类连接本地后端
# 必须在 import controller 之前设置
# ═══════════════════════════════════════════════════════════
os.environ['DESK_PET_API_URL'] = 'http://127.0.0.1:5000'

PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, PROJECT_ROOT)


def _start_local_backend():
    """启动本地 Flask 后端（SQLite），在后台线程运行"""
    from service.sql.sql_service import init_db
    init_db()
    logger.info("[main_local] 本地 SQLite 数据库初始化完成")

    from net_connect import app as flask_app

    def _run():
        flask_app.run(host="127.0.0.1", port=5000, debug=False, use_reloader=False)

    t = threading.Thread(target=_run, daemon=True)
    t.start()
    time.sleep(0.8)
    logger.info("[main_local] Flask 后端已启动: http://127.0.0.1:5000")
    return t


def main():
    logger.info("=" * 60)
    logger.info("Desk Pet - 本地后端测试（完整 App 流程）")
    logger.info("=" * 60)

    # 1. 启动本地后端
    _start_local_backend()

    # 2. 运行正常 App 流程（登录 → 桌宠 → 聊天/日记/设置）
    from controller.app_controller import AppController

    app_controller = AppController()

    try:
        exit_code = app_controller.run()
    except KeyboardInterrupt:
        logger.info("[main_local] 用户中断")
        exit_code = 0
    except Exception as e:
        logger.error(f"[main_local] 应用异常: {e}", exc_info=True)
        exit_code = 1
    finally:
        app_controller.shutdown()

    logger.info("[main_local] 应用已退出")
    sys.exit(exit_code)


if __name__ == '__main__':
    main()
