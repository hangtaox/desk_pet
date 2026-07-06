"""
语音转文字服务（ASR）— 使用 DashScope 官方 SDK

非流式（本地文件）：Recognition.call(file)
流式（麦克风实时）：Recognition.start() + send_audio_frame() + stop()

用法：
    from utils.speech_to_text import speech_to_text, speech_to_text_from_file

    text = speech_to_text(wav_bytes)
    text = speech_to_text_from_file("audio.wav")
"""

import os
import tempfile
from utils.logger import logger
from typing import Optional, List

from dashscope.audio.asr import (
    Recognition,
    RecognitionCallback,
    RecognitionResult,
)


DEFAULT_MODEL = "paraformer-realtime-v2"
DEFAULT_SAMPLE_RATE = 16000
DEFAULT_FORMAT = "wav"


def _resolve_api_key(api_key: Optional[str]) -> str:
    if api_key:
        return api_key
    env_key = os.getenv("DASHSCOPE_API_KEY")
    if env_key:
        return env_key
    try:
        from utils.config_loader import get_asr_config
        key = get_asr_config().get("api_key", "")
        if key:
            return key
    except Exception:
        pass
    raise ValueError(
        "请提供 api_key 参数，或设置环境变量 DASHSCOPE_API_KEY，"
        "或在 config.json 中配置 asr.api_key"
    )


class _CollectorCallback(RecognitionCallback):
    """非流式调用时的回调，收集识别文本"""

    def __init__(self):
        self._texts: List[str] = []

    def on_open(self) -> None:
        pass

    def on_event(self, result: RecognitionResult) -> None:
        sentence = result.get_sentence()
        if isinstance(sentence, dict):
            text = sentence.get("text", "")
            if text:
                self._texts.append(text)

    def on_complete(self) -> None:
        pass

    def on_error(self, result: RecognitionResult) -> None:
        pass

    def on_close(self) -> None:
        pass

    @property
    def full_text(self) -> str:
        return "".join(self._texts)


def _extract_text(result) -> str:
    """从 RecognitionResult 提取文本"""
    if result is None:
        return ""
    # result 可能是 dict (status_code 200 时有 output.sentence) 或 RecognitionResult 对象
    if isinstance(result, dict):
        sentences = result.get("output", {}).get("sentence", [])
        if isinstance(sentences, list):
            return "".join(
                s.get("text", "") if isinstance(s, dict) else ""
                for s in sentences
            )
        return ""
    # RecognitionResult 对象
    sentences = result.get_sentence()
    if isinstance(sentences, list):
        return "".join(
            s.get("text", "") if isinstance(s, dict) else ""
            for s in sentences
        )
    elif isinstance(sentences, dict):
        return sentences.get("text", "")
    return ""


def speech_to_text(
    audio_data: bytes,
    api_key: Optional[str] = None,
    model: str = DEFAULT_MODEL,
    sample_rate: int = DEFAULT_SAMPLE_RATE,
    audio_format: str = DEFAULT_FORMAT,
) -> str:
    """
    将音频字节数据转为文字（非流式，写入临时文件后调用 SDK）。

    Args:
        audio_data: WAV/PCM 音频字节数据
        api_key: API Key，不传则从环境变量/config读取
        model: 模型名，默认 paraformer-realtime-v2
        sample_rate: 采样率，默认 16000
        audio_format: 音频格式，默认 wav

    Returns:
        识别出的文本。失败返回空字符串。
    """
    api_key = _resolve_api_key(api_key)

    if not audio_data or len(audio_data) < 1000:
        logger.warning("[ASR] 音频数据太短")
        return ""

    tmp = tempfile.NamedTemporaryFile(suffix=f".{audio_format}", delete=False)
    try:
        tmp.write(audio_data)
        tmp.close()

        callback = _CollectorCallback()
        recognition = Recognition(
            model=model,
            callback=callback,
            api_key=api_key,
            sample_rate=sample_rate,
            format=audio_format,
            language_hints=["zh"],
        )
        result: RecognitionResult = recognition.call(tmp.name)

        # SDK 返回的 result 可能为 None，用 callback 收集的文本兜底
        text = _extract_text(result) or callback.full_text

        if text:
            logger.info(f"[ASR] 识别成功: {text[:80]}{'…' if len(text) > 80 else ''}")
        else:
            logger.warning("[ASR] 识别结果为空")

        return text

    except Exception as e:
        logger.error(f"[ASR] 识别失败: {type(e).__name__}: {e}")
        return ""
    finally:
        try:
            os.unlink(tmp.name)
        except Exception:
            pass


def speech_to_text_from_file(
    file_path: str,
    api_key: Optional[str] = None,
    model: str = DEFAULT_MODEL,
) -> str:
    """
    从音频文件读取并转为文字（非流式，直接传文件路径给 SDK）。

    Args:
        file_path: 音频文件路径
        api_key: API Key
        model: 模型名

    Returns:
        识别出的文本
    """
    api_key = _resolve_api_key(api_key)

    if not os.path.exists(file_path):
        raise FileNotFoundError(f"音频文件不存在: {file_path}")

    ext = os.path.splitext(file_path)[1].lower().lstrip(".")
    audio_format = ext if ext in ("wav", "pcm", "mp3", "opus", "speex", "aac", "amr") else "wav"

    # 从 WAV 头读取真实采样率
    sample_rate = DEFAULT_SAMPLE_RATE
    if audio_format == "wav":
        try:
            import wave
            with wave.open(file_path, "rb") as w:
                sr = w.getframerate()
                if 8000 <= sr <= 48000:
                    sample_rate = sr
        except Exception:
            pass

    callback = _CollectorCallback()
    recognition = Recognition(
        model=model,
        callback=callback,
        api_key=api_key,
        sample_rate=sample_rate,
        format=audio_format,
        language_hints=["zh"],
    )
    result: RecognitionResult = recognition.call(file_path)

    text = _extract_text(result) or callback.full_text

    if text:
        logger.info(f"[ASR] 识别成功: {text[:80]}{'…' if len(text) > 80 else ''}")
    else:
        logger.warning("[ASR] 识别结果为空")

    return text


if __name__ == "__main__":
    import sys
    if len(sys.argv) < 2:
        print("用法: python speech_to_text.py <音频文件路径>")
        sys.exit(1)
    result = speech_to_text_from_file(sys.argv[1])
    print(f"\n识别结果: {result}")
