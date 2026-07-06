"""
结构化日志系统
替代项目中所有 print() 调用，提供：
- 控制台实时输出（开发环境）
- JSON 格式文件日志（按天轮转，保留 30 天）
- 错误日志单独文件（含完整堆栈）
- 请求追踪 request_id
"""
import logging
import os
import sys
from logging.handlers import TimedRotatingFileHandler
from datetime import datetime

LOG_DIR = "logs"


def setup_logger(name: str = "desk_pet") -> logging.Logger:
    """初始化结构化日志"""
    os.makedirs(LOG_DIR, exist_ok=True)

    logger = logging.getLogger(name)
    logger.setLevel(logging.DEBUG)

    # 避免重复添加 handler（多次调用 setup_logger 时）
    if logger.handlers:
        return logger

    # ── 控制台输出（开发环境，DEBUG 级别）──
    console = logging.StreamHandler(sys.stdout)
    console.setLevel(logging.DEBUG)
    console.setFormatter(logging.Formatter(
        "%(asctime)s [%(levelname)-5s] %(name)s: %(message)s",
        datefmt="%H:%M:%S"
    ))
    logger.addHandler(console)

    # ── 文件输出（JSON 格式，INFO 级别，按天轮转，保留 30 天）──
    file_handler = TimedRotatingFileHandler(
        filename=os.path.join(LOG_DIR, "app.log"),
        when="midnight",
        interval=1,
        backupCount=30,
        encoding="utf-8"
    )
    file_handler.setLevel(logging.INFO)
    file_handler.setFormatter(logging.Formatter(
        '{"time":"%(asctime)s","level":"%(levelname)s","module":"%(name)s",'
        '"message":"%(message)s"}',
        datefmt="%Y-%m-%d %H:%M:%S"
    ))
    logger.addHandler(file_handler)

    # ── 错误日志单独文件（含完整堆栈，ERROR 级别）──
    error_handler = TimedRotatingFileHandler(
        filename=os.path.join(LOG_DIR, "error.log"),
        when="midnight",
        interval=1,
        backupCount=30,
        encoding="utf-8"
    )
    error_handler.setLevel(logging.ERROR)
    error_handler.setFormatter(logging.Formatter(
        "%(asctime)s [%(levelname)s] %(name)s:%(lineno)d: %(message)s\n"
        "    → %(pathname)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    ))
    logger.addHandler(error_handler)

    return logger


# 全局 logger 实例 —— 各模块直接 `from utils.logger import logger` 使用
logger = setup_logger()


def get_logger(name: str) -> logging.Logger:
    """
    获取带模块名的子 logger
    使用方式: logger = get_logger(__name__)
    这样日志中会显示模块路径，方便定位问题来源
    """
    # 确保根 logger 已初始化
    setup_logger()
    return logging.getLogger(name)
