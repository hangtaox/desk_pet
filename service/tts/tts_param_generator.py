"""
TTS 参数生成器 — LLM 一次性完成切句 + 语音参数生成

替代原来的 sentence_splitter + EMOTION_INSTRUCTIONS 硬编码。
LLM 结合角色语音人设 + 全文上下文，输出切分后的句子及每句的 5 个 TTS 参数。

用法：
    from service.tts.tts_param_generator import generate_tts_params

    result = generate_tts_params(full_text="你好呀！今天天气真好。", character_key="yoimiya")
    # → [
    #     {"text": "你好呀！", "speech_rate": 1.2, "pitch_rate": 1.1,
    #      "volume": 65, "language_type": None, "instructions": "..."},
    #     ...
    #   ]"""
import json
import re
from typing import List, Dict, Optional
from utils.logger import logger

from service.llm.llm_service import LLMService
from service.config_loader.character_loader import config_loader as _char_loader


def generate_tts_params(
    full_text: str,
    character_key: str = "yoimiya",
) -> List[Dict[str, object]]:
    """
    LLM 一次性完成切句 + TTS 参数生成。

    Args:
        full_text: 完整的 AI 回复文本
        character_key: 角色标识

    Returns:
        list[dict]: 每项 {"text": str, "speech_rate": float, "pitch_rate": float,
                         "volume": int, "language_type": str|None,
                         "instructions": str|None}
        失败时返回只含一个默认参数的列表。
    """
    if not full_text or not full_text.strip():
        return []

    # 1. 加载角色语音设定 prompt（已内含切分指令）
    voice_profile = _char_loader.get_tts_voice_profile(character_key)
    if not voice_profile:
        logger.warning("[TTS-ParamGen] 未找到 tts_voice_profile，使用默认参数")
        return [_default_result(full_text.strip())]

    character_name = _char_loader.get_character_name(character_key) or "角色"

    # 2. 构建 prompt（只传 full_context，不传分好的句子）
    prompt = voice_profile.format(
        character_name=character_name,
        full_context=full_text.strip(),
    )

    # 3. 调用 LLM
    messages = [{"role": "user", "content": prompt}]
    try:
        llm = LLMService()
        response = llm.get_response(messages)
    except Exception as e:
        logger.error(f"[TTS-ParamGen] LLM 调用失败: {e}，使用默认参数")
        return [_default_result(full_text.strip())]

    # 4. 解析 JSON
    results = _parse_llm_response(response)
    if results:
        logger.info(f"[TTS-ParamGen] LLM 切分为 {len(results)} 句并生成参数")
        return results

    logger.warning("[TTS-ParamGen] JSON 解析失败，使用默认参数")
    return [_default_result(full_text.strip())]


def _default_result(text: str) -> Dict[str, object]:
    return {
        "text": text,
        "speech_rate": 1.0,
        "pitch_rate": 1.0,
        "volume": 50,
        "language_type": None,
        "instructions": None,
    }


def _parse_llm_response(response: str) -> Optional[List[Dict]]:
    """从 LLM 响应中提取 JSON 数组"""
    text = response.strip()
    # 去掉 markdown 代码块
    if text.startswith("```"):
        lines = text.split("\n")
        json_lines = []
        in_json = False
        for line in lines:
            if line.startswith("```") and not in_json:
                in_json = True
                continue
            if line.startswith("```") and in_json:
                break
            if in_json:
                json_lines.append(line)
        text = "\n".join(json_lines)

    try:
        result = json.loads(text)
        if not isinstance(result, list) or len(result) == 0:
            return None
        # 补全字段
        for item in result:
            if "text" not in item or not item["text"].strip():
                continue
            item.setdefault("speech_rate", 1.0)
            item.setdefault("pitch_rate", 1.0)
            item.setdefault("volume", 50)
            item.setdefault("language_type", None)
            item.setdefault("instructions", None)
        # 过滤掉没有 text 的项
        result = [r for r in result if r.get("text", "").strip()]
        return result if result else None
    except json.JSONDecodeError as e:
        logger.error(f"[TTS-ParamGen] JSON 解析错误: {e}")
        logger.debug(f"[TTS-ParamGen] 原始响应: {text[:300]}")
        return None
