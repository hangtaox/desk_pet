"""
通用 JSON 配置加载器
从 config.json 读取所有私有配置（API Key、端口等），替代硬编码

使用方式:
    from utils.config_loader import get_config, get_deepseek_config, get_server_config

配置文件路径:
    1. 环境变量 DESK_PET_CONFIG 指定的路径
    2. 默认: 项目根目录下的 config.json
"""
import json
import os
from typing import Any, Dict


_config_cache: Dict[str, Any] | None = None


def _get_config_path() -> str:
    """获取配置文件路径"""
    env_path = os.environ.get('DESK_PET_CONFIG')
    if env_path and os.path.exists(env_path):
        return env_path

    # 默认：项目根目录下的 config.json
    project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    default_path = os.path.join(project_root, 'config.json')
    return default_path


def load_config() -> Dict[str, Any]:
    """加载完整配置（带缓存，只读一次文件）"""
    global _config_cache
    if _config_cache is not None:
        return _config_cache

    config_path = _get_config_path()
    if not os.path.exists(config_path):
        raise FileNotFoundError(
            f"配置文件不存在: {config_path}\n"
            f"请复制 config.json.example 为 config.json 并填入你的 API Key"
        )

    with open(config_path, 'r', encoding='utf-8') as f:
        _config_cache = json.load(f)

    return _config_cache


def get_config(*keys: str, default: Any = None) -> Any:
    """
    按路径获取配置值，例如 get_config('deepseek', 'api_key')

    Args:
        *keys: 配置的键路径
        default: 默认值（找不到时返回）

    Returns:
        配置值，或 default
    """
    try:
        cfg = load_config()
        for key in keys:
            cfg = cfg[key]
        return cfg
    except (KeyError, TypeError, FileNotFoundError):
        return default


# ==================== 便捷函数 ====================

def get_deepseek_config() -> Dict[str, str]:
    """获取 DeepSeek API 配置"""
    cfg = load_config()
    ds = cfg.get('deepseek', {})
    return {
        'api_key': ds.get('api_key', ''),
        'base_url': ds.get('base_url', 'https://api.deepseek.com'),
        'model': ds.get('model', 'deepseek-v4-pro'),
    }


def get_server_config() -> Dict[str, Any]:
    """获取服务器配置"""
    cfg = load_config()
    srv = cfg.get('server', {})
    return {
        'port': int(srv.get('port', 5000)),
        'host': srv.get('host', '0.0.0.0'),
        'debug': bool(srv.get('debug', False)),
    }


def get_tavily_config() -> Dict[str, str]:
    """获取 Tavily 搜索 API 配置"""
    cfg = load_config()
    tv = cfg.get('tavily', {})
    return {
        'api_key': tv.get('api_key', ''),
        'base_url': tv.get('base_url', 'https://api.tavily.com/search'),
    }


def get_dashscope_config() -> Dict[str, str]:
    """获取阿里云 DashScope API 配置"""
    cfg = load_config()
    ds = cfg.get('dashscope', {})
    return {
        'api_key': ds.get('api_key', ''),
        'base_url': ds.get('base_url', 'https://dashscope.aliyuncs.com/compatible-mode/v1'),
        'model': ds.get('model', 'qwen3.5-397b-a17b'),
    }


def get_client_config() -> Dict[str, str]:
    """获取客户端配置（API 服务器地址）"""
    cfg = load_config()
    cl = cfg.get('client', {})
    return {
        'api_url': cl.get('api_url', 'http://localhost:5000'),
    }
