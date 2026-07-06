"""
config.json 读写 — 纯 I/O 函数，无业务逻辑
"""

import json
import os
import copy
from typing import Any, Dict, List


def _project_root() -> str:
    return os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def _config_path() -> str:
    return os.path.join(_project_root(), 'config.json')


# ---- 底层读写 ----

def read_config() -> Dict[str, Any]:
    """读取 config.json 完整内容（返回可变副本）"""
    path = _config_path()
    if not os.path.exists(path):
        return {}
    with open(path, 'r', encoding='utf-8') as f:
        return json.load(f)


def write_config(data: Dict[str, Any]) -> None:
    """覆盖写入 config.json"""
    with open(_config_path(), 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=4)


# ---- 供应商 ----

def read_providers() -> List[Dict[str, str]]:
    """
    读取 API 供应商列表
    兼容新格式 providers 数组和旧格式独立 key（如 deepseek）
    """
    cfg = read_config()
    providers = cfg.get('providers')
    if providers:
        return copy.deepcopy(providers)

    # 回退：从旧格式提取
    known = ['deepseek', 'asr', 'tts_api', 'tavily']
    result = []
    for key in known:
        if key in cfg:
            info = cfg[key]
            result.append({
                'name': key.capitalize(),
                'url': info.get('base_url', info.get('url', '')),
                'api_key': info.get('api_key', ''),
            })
    return result


def write_providers(providers: List[Dict[str, str]]) -> None:
    """写入供应商列表（新格式 + 旧格式兼容）"""
    cfg = read_config()
    cfg['providers'] = [
        {'name': p.get('name', ''), 'url': p.get('url', ''), 'api_key': p.get('api_key', '')}
        for p in providers if p.get('name')
    ]
    # 向后兼容旧格式 key
    known_map = {'deepseek': 'deepseek', 'asr': 'asr', 'tts_api': 'tts_api', 'tavily': 'tavily'}
    for p in cfg['providers']:
        name_lower = p['name'].lower()
        if name_lower in known_map:
            old_cfg = read_config()
            cfg[name_lower] = {
                'api_key': p['api_key'],
                'base_url': p['url'],
            }
            if name_lower in old_cfg and 'model' in old_cfg.get(name_lower, {}):
                cfg[name_lower]['model'] = old_cfg[name_lower]['model']
    write_config(cfg)


# ---- TTS ----

def read_tts() -> Dict[str, Any]:
    """读取 TTS 全局配置"""
    cfg = read_config()
    tts = cfg.get('tts', {})
    return {
        'enabled': tts.get('enabled', True),
        't2s_model_path': tts.get('t2s_model_path', ''),
        'vits_model_path': tts.get('vits_model_path', ''),
        'ref_audio_path': tts.get('ref_audio_path', ''),
        'ref_text': tts.get('ref_text', ''),
        'language': tts.get('language', '中文'),
        'speed': tts.get('speed', '正常'),
    }


def write_tts(tts: Dict[str, Any]) -> None:
    """写入 TTS 全局配置"""
    cfg = read_config()
    cfg['tts'] = {
        'enabled': tts.get('enabled', True),
        't2s_model_path': tts.get('t2s_model_path', ''),
        'vits_model_path': tts.get('vits_model_path', ''),
        'ref_audio_path': tts.get('ref_audio_path', ''),
        'ref_text': tts.get('ref_text', ''),
        'language': tts.get('language', '中文'),
        'speed': tts.get('speed', '正常'),
    }
    write_config(cfg)
