#!/usr/bin/env python3
"""
Desk Pet - 桌面宠物应用入口

使用方法:
    python main.py

架构说明:
    - controller/: 业务逻辑控制层
        - app_controller.py: 主控制器，管理应用生命周期
        - auth_controller.py: 登录/注册控制器
        - diary_controller.py: 窥屏/日记控制器
    - ui/: 用户界面层
    - service/: 业务服务层
"""

import sys
from controller.app_controller import AppController
from utils.logger import logger


def main():
    """应用入口函数"""
    logger.info("=" * 50)
    logger.info("Desk Pet - 桌面宠物")
    logger.info("=" * 50)

    # 创建主控制器
    app_controller = AppController()

    try:
        # 运行应用
        exit_code = app_controller.run()
    except KeyboardInterrupt:
        logger.info("[Main] 用户中断")
        exit_code = 0
    except Exception as e:
        logger.error(f"[Main] 应用异常: {e}", exc_info=True)
        exit_code = 1
    finally:
        # 清理资源
        app_controller.shutdown()

    logger.info("[Main] 应用已退出")
    sys.exit(exit_code)


if __name__ == '__main__':
    main()
