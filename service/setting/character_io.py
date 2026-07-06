"""
角色配置文件读写 — 纯 I/O 函数，无业务逻辑
操作对象: character_prompts.yaml + few_shot.json
"""

import json
import os
from typing import Any, Dict, List

import yaml


def _project_root() -> str:
    return os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def _yaml_path() -> str:
    return os.path.join(_project_root(), 'assets', 'character_prompts', 'character_prompts.yaml')


def _fewshot_path() -> str:
    return os.path.join(_project_root(), 'assets', 'character_prompts', 'few_shot.json')


# ---- YAML ----

def _read_yaml() -> dict:
    path = _yaml_path()
    if not os.path.exists(path):
        return {}
    with open(path, 'r', encoding='utf-8') as f:
        return yaml.safe_load(f) or {}


def _write_yaml(data: dict) -> None:
    with open(_yaml_path(), 'w', encoding='utf-8') as f:
        yaml.dump(data, f, allow_unicode=True, default_flow_style=False, sort_keys=False)


# ---- Few-shot JSON ----

def _read_fewshot() -> dict:
    path = _fewshot_path()
    if not os.path.exists(path):
        return {}
    with open(path, 'r', encoding='utf-8') as f:
        return json.load(f)


def _write_fewshot(data: dict) -> None:
    with open(_fewshot_path(), 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


# ---- 公共接口 ----

def read_characters() -> List[Dict[str, Any]]:
    """
    读取所有角色配置（合并 YAML + few-shot JSON）

    返回: [{char_key, name, avatar, prompt, few_shots, tts_config}, ...]
    """
    yaml_data = _read_yaml()
    few_shots = _read_fewshot()
    result = []
    for char_key, char_data in yaml_data.items():
        result.append({
            'char_key': char_key,
            'name': char_data.get('name', char_key),
            'avatar': char_data.get('avatar', ''),
            'prompt': char_data.get('prompt', ''),
            'tts_config': char_data.get('tts_config', {}),
            'few_shots': few_shots.get(char_key, []),
        })
    return result


def write_character(char_key: str, data: Dict[str, Any]) -> None:
    """
    保存单个角色（YAML + few-shot JSON）

    Args:
        char_key: 角色标识
        data: {name, avatar, prompt, tts_config, few_shots}
    """
    # YAML
    yaml_data = _read_yaml()
    if char_key not in yaml_data:
        yaml_data[char_key] = {}
    yaml_data[char_key]['name'] = data.get('name', char_key)
    yaml_data[char_key]['prompt'] = data.get('prompt', '')
    if data.get('avatar'):
        yaml_data[char_key]['avatar'] = data['avatar']
    if data.get('tts_config'):
        yaml_data[char_key]['tts_config'] = data['tts_config']
    _write_yaml(yaml_data)

    # Few-shot
    if 'few_shots' in data:
        few_shots = _read_fewshot()
        few_shots[char_key] = data['few_shots']
        _write_fewshot(few_shots)


def delete_character(char_key: str) -> None:
    """删除一个角色（从 YAML 和 few-shot JSON 中移除）"""
    # YAML
    yaml_data = _read_yaml()
    if char_key in yaml_data:
        del yaml_data[char_key]
        _write_yaml(yaml_data)

    # Few-shot
    few_shots = _read_fewshot()
    if char_key in few_shots:
        del few_shots[char_key]
        _write_fewshot(few_shots)
