"""
Qwen3-TTS 语音克隆与合成服务

流程分为两步：
  1. 声音复刻（enrollment）：上传参考音频 → 获得 voice_id
  2. 语音合成（synthesis）：使用 voice_id + 文本 → 生成音频

支持参数：
  - speech_rate : 语速 [0.5 ~ 2.0]，默认 1.0
  - pitch_rate  : 音调 [0.5 ~ 2.0]，默认 1.0
  - volume      : 音量 [0 ~ 100]，默认 50
  - instructions: 自然语言风格指令，如 "用开心活泼的语气说话"

参考文档：https://help.aliyun.com/zh/model-studio/voice-cloning-user-guide
"""

import base64
import json
import os
import pathlib
import time
from typing import Optional

import requests
from utils.logger import logger


# ==================== 配置常量 ====================

DASHSCOPE_BASE_URL = "https://dashscope.aliyuncs.com/api/v1"
ENROLLMENT_MODEL = "qwen-voice-enrollment"
TTS_MODEL = "qwen3-tts-vc-2026-01-22"

# TTS HTTP API 路径
TTS_API_PATH = "/services/aigc/multimodal-generation/generation"

# 音色缓存文件（避免重复注册相同音频）
VOICE_CACHE_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__)))), "assets", "tts", "voice_cache")


# ==================== 声音复刻 ====================

def enroll_voice(
    audio_path: str,
    preferred_name: str = "desk_pet_voice",
    api_key: Optional[str] = None,
) -> str:
    """
    上传参考音频，创建克隆音色，返回 voice_id。

    Args:
        audio_path: 参考音频文件路径（.wav / .mp3 等）
        preferred_name: 音色昵称（仅用于标识）
        api_key: 百炼 API Key，不传则从环境变量 DASHSCOPE_API_KEY 读取

    Returns:
        voice_id: 克隆音色的唯一标识符

    Raises:
        FileNotFoundError: 音频文件不存在
        RuntimeError: API 调用失败
    """
    if not os.path.exists(audio_path):
        raise FileNotFoundError(f"参考音频不存在: {audio_path}")

    api_key = api_key or os.getenv("DASHSCOPE_API_KEY")
    if not api_key:
        try:
            from utils.config_loader import get_tts_api_config
            api_key = get_tts_api_config().get("api_key", "")
        except Exception:
            pass
    if not api_key:
        raise ValueError("请提供 api_key 参数，或设置环境变量 DASHSCOPE_API_KEY，或在 config.json 中配置 tts_api.api_key")

    # 读取音频并转为 data URI
    file_bytes = pathlib.Path(audio_path).read_bytes()
    # 根据扩展名推断 MIME 类型
    ext = os.path.splitext(audio_path)[1].lower()
    mime_map = {".wav": "audio/wav", ".mp3": "audio/mpeg", ".m4a": "audio/mp4"}
    mime_type = mime_map.get(ext, "audio/wav")
    data_uri = f"data:{mime_type};base64,{base64.b64encode(file_bytes).decode()}"

    url = f"{DASHSCOPE_BASE_URL}/services/audio/tts/customization"
    payload = {
        "model": ENROLLMENT_MODEL,
        "input": {
            "action": "create",
            "target_model": TTS_MODEL,
            "preferred_name": preferred_name,
            "audio": {"data": data_uri},
        },
    }
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }

    resp = requests.post(url, json=payload, headers=headers, timeout=60)
    data = resp.json()

    if resp.status_code != 200 or "output" not in data:
        raise RuntimeError(f"声音注册失败 [{resp.status_code}]: {data}")

    voice_id = data["output"]["voice"]
    logger.info(f"[TTS] 声音注册成功，voice_id = {voice_id}")
    return voice_id


# ==================== 语音合成 ====================

def synthesize(
    text: str,
    voice_id: str,
    api_key: Optional[str] = None,
    model: str = TTS_MODEL,
    speech_rate: Optional[float] = None,
    pitch_rate: Optional[float] = None,
    volume: Optional[int] = None,
    language_type: Optional[str] = None,
    instructions: Optional[str] = None,
) -> bytes:
    """
    使用克隆音色合成语音，返回 WAV 音频数据。

    Args:
        text: 要合成的文本
        voice_id: 克隆音色 ID（由 enroll_voice 返回）
        api_key: 百炼 API Key
        model: TTS 模型名
        speech_rate: 语速 [0.5 ~ 2.0]，默认 1.0。越小越慢，越大越快
        pitch_rate: 音调 [0.5 ~ 2.0]，默认 1.0。越小越低，越大越高
        volume: 音量 [0 ~ 100]，默认 50
        language_type: 语言类型，如 'Chinese'、'English'，默认自动识别
        instructions: 自然语言风格指令，例如：
            - "用开心活泼的语气说话"
            - "用温柔低沉的声音，像在讲睡前故事"
            - "语速快一点，像体育解说员"
            - "充满好奇和惊喜的感觉"

    Returns:
        WAV 音频字节数据

    Raises:
        RuntimeError: 合成失败
    """
    api_key = api_key or os.getenv("DASHSCOPE_API_KEY")
    if not api_key:
        try:
            from utils.config_loader import get_tts_api_config
            api_key = get_tts_api_config().get("api_key", "")
        except Exception:
            pass
    if not api_key:
        raise ValueError("请提供 api_key 参数，或设置环境变量 DASHSCOPE_API_KEY，或在 config.json 中配置 tts_api.api_key")

    # 构建 input 参数
    input_data = {"text": text, "voice": voice_id}
    if speech_rate is not None:
        input_data["speech_rate"] = speech_rate
    if pitch_rate is not None:
        input_data["pitch_rate"] = pitch_rate
    if volume is not None:
        input_data["volume"] = volume
    if language_type is not None:
        input_data["language_type"] = language_type
    if instructions is not None:
        input_data["instructions"] = instructions

    url = f"{DASHSCOPE_BASE_URL}{TTS_API_PATH}"
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": model,
        "input": input_data,
        "parameters": {},
    }

    resp = requests.post(url, json=payload, headers=headers, timeout=120)
    data = resp.json()

    if resp.status_code != 200:
        raise RuntimeError(
            f"语音合成失败 [{resp.status_code}]: {data.get('message', data)}"
        )

    output = data.get("output")
    if not output or "audio" not in output:
        raise RuntimeError(f"语音合成返回数据异常: {data}")

    audio = output["audio"]

    # 方式一：从 OSS URL 下载
    if audio.get("url"):
        audio_bytes = _download_audio(audio["url"])
        logger.info(f"[TTS] 语音合成成功（URL 下载），音频大小: {len(audio_bytes)} bytes")
        return audio_bytes

    # 方式二：从 base64 data 解码
    if audio.get("data"):
        audio_b64 = audio["data"]
        if audio_b64:
            audio_bytes = base64.b64decode(audio_b64)
            logger.info(f"[TTS] 语音合成成功（base64），音频大小: {len(audio_bytes)} bytes")
            return audio_bytes

    raise RuntimeError(f"语音合成返回数据为空: {audio}")


# ==================== 便捷函数 ====================

def synthesize_to_file(
    text: str,
    voice_id: str,
    output_path: str,
    api_key: Optional[str] = None,
    model: str = TTS_MODEL,
    speech_rate: Optional[float] = None,
    pitch_rate: Optional[float] = None,
    volume: Optional[int] = None,
    language_type: Optional[str] = None,
    instructions: Optional[str] = None,
) -> str:
    """
    合成语音并保存为 WAV 文件。

    Args:
        text: 要合成的文本
        voice_id: 克隆音色 ID
        output_path: 输出文件路径（.wav）
        api_key: 百炼 API Key
        model: TTS 模型名
        speech_rate: 语速 [0.5 ~ 2.0]
        pitch_rate: 音调 [0.5 ~ 2.0]
        volume: 音量 [0 ~ 100]
        language_type: 语言类型
        instructions: 风格指令

    Returns:
        输出文件路径
    """
    wav_data = synthesize(
        text=text,
        voice_id=voice_id,
        api_key=api_key,
        model=model,
        speech_rate=speech_rate,
        pitch_rate=pitch_rate,
        volume=volume,
        language_type=language_type,
        instructions=instructions,
    )

    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
    with open(output_path, "wb") as f:
        f.write(wav_data)

    logger.info(f"[TTS] 音频已保存到: {output_path}")
    return output_path


def get_or_create_voice(
    audio_path: str,
    api_key: Optional[str] = None,
    cache_key: Optional[str] = None,
) -> str:
    """
    获取缓存的 voice_id，或创建新的（避免重复注册）。

    缓存基于音频文件的 MD5 或自定义 cache_key。

    Args:
        audio_path: 参考音频路径
        api_key: 百炼 API Key
        cache_key: 自定义缓存标识（用于区分不同角色/用途）

    Returns:
        voice_id
    """
    cache_key = cache_key or os.path.basename(audio_path)
    os.makedirs(VOICE_CACHE_DIR, exist_ok=True)
    cache_file = os.path.join(VOICE_CACHE_DIR, f"{cache_key}.json")

    # 尝试读取缓存
    if os.path.exists(cache_file):
        with open(cache_file, "r", encoding="utf-8") as f:
            cached = json.load(f)
        # 验证缓存的音频路径未变更（简单对比文件名和大小）
        cached_path = cached.get("audio_path", "")
        cached_size = cached.get("audio_size", 0)
        current_size = os.path.getsize(audio_path)
        if cached_path == audio_path and cached_size == current_size:
            logger.info(f"[TTS] 使用缓存的 voice_id: {cached['voice_id']}")
            return cached["voice_id"]

    # 创建新音色
    voice_id = enroll_voice(audio_path, api_key=api_key)
    with open(cache_file, "w", encoding="utf-8") as f:
        json.dump({
            "voice_id": voice_id,
            "audio_path": audio_path,
            "audio_size": os.path.getsize(audio_path),
            "created_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        }, f, ensure_ascii=False, indent=2)

    return voice_id


# ==================== 内部工具 ====================

def _download_audio(url: str, timeout: int = 30) -> bytes:
    """从 OSS 签名 URL 下载音频文件，并修复可能损坏的 WAV 头。"""
    resp = requests.get(url, timeout=timeout)
    if resp.status_code != 200:
        raise RuntimeError(f"音频下载失败 [{resp.status_code}]: {resp.text[:200]}")
    data = resp.content
    # 百炼 TTS 返回的 WAV 文件头中文件大小字段可能不正确，自动修复
    if data[:4] == b"RIFF" and len(data) > 44:
        data = _fix_wav_header(data)
    return data


def _fix_wav_header(data: bytes) -> bytes:
    """修复 WAV 文件头中的文件大小和数据大小字段。"""
    file_size = len(data)
    # RIFF chunk size = file_size - 8
    riff_size = file_size - 8
    # data chunk size = file_size - 44 (standard PCM WAV header)
    data_size = file_size - 44

    fixed = bytearray(data)
    # 修复 RIFF 大小 (offset 4, 4 bytes little-endian)
    fixed[4:8] = riff_size.to_bytes(4, "little")
    # 修复 data 大小 (offset 40, 4 bytes little-endian)
    fixed[40:44] = data_size.to_bytes(4, "little")
    return bytes(fixed)


def concat_wav_files(file_paths: list[str], output_path: str) -> str:
    """
    将多个 WAV 文件拼接成一个 WAV 文件。

    要求所有文件具有相同的采样率、声道数和位深度。
    拼接完成后删除原始文件。

    Args:
        file_paths: 按顺序排列的 WAV 文件路径列表
        output_path: 输出文件路径

    Returns:
        str: 输出文件路径
    """
    import struct

    if not file_paths:
        raise ValueError("文件列表为空")

    if len(file_paths) == 1:
        # 只有一个文件，直接复制并清理
        import shutil
        shutil.copy2(file_paths[0], output_path)
        _cleanup_temp_files(file_paths)
        return output_path

    # 读取第一个文件获取格式信息
    all_pcm = bytearray()
    sample_rate = None
    channels = None
    bits_per_sample = None

    for i, fpath in enumerate(file_paths):
        with open(fpath, "rb") as f:
            data = f.read()

        # 解析 WAV 头
        if data[:4] != b"RIFF" or data[8:12] != b"WAVE":
            raise ValueError(f"不是有效的 WAV 文件: {fpath}")

        fmt_chunk_offset = 12
        while fmt_chunk_offset < len(data):
            chunk_id = data[fmt_chunk_offset:fmt_chunk_offset + 4]
            chunk_size = struct.unpack_from("<I", data, fmt_chunk_offset + 4)[0]
            if chunk_id == b"fmt ":
                audio_format = struct.unpack_from("<H", data, fmt_chunk_offset + 8)[0]
                ch = struct.unpack_from("<H", data, fmt_chunk_offset + 10)[0]
                sr = struct.unpack_from("<I", data, fmt_chunk_offset + 12)[0]
                bps = struct.unpack_from("<H", data, fmt_chunk_offset + 22)[0]

                if audio_format != 1:  # PCM
                    raise ValueError(f"不支持的音频格式: {fpath} (仅支持 PCM)")

                if sample_rate is None:
                    sample_rate, channels, bits_per_sample = sr, ch, bps
                elif sr != sample_rate or ch != channels or bps != bits_per_sample:
                    raise ValueError(
                        f"音频格式不一致: {fpath} (sr={sr}, ch={ch}, bps={bps}), "
                        f"期望 (sr={sample_rate}, ch={channels}, bps={bits_per_sample})"
                    )
                break
            fmt_chunk_offset += 8 + chunk_size

        # 找到 data chunk 并提取 PCM 数据
        data_offset = 12
        while data_offset < len(data):
            chunk_id = data[data_offset:data_offset + 4]
            chunk_size = struct.unpack_from("<I", data, data_offset + 4)[0]
            if chunk_id == b"data":
                pcm_start = data_offset + 8
                all_pcm.extend(data[pcm_start:pcm_start + chunk_size])
                break
            data_offset += 8 + chunk_size

    # 构建合并后的 WAV 文件
    merged = _build_wav(bytes(all_pcm), sample_rate, channels, bits_per_sample)

    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
    with open(output_path, "wb") as f:
        f.write(merged)

    # 清理原始临时文件
    _cleanup_temp_files(file_paths)

    return output_path


def _cleanup_temp_files(file_paths: list[str]) -> None:
    """删除临时音频文件"""
    for fpath in file_paths:
        try:
            if os.path.exists(fpath):
                os.remove(fpath)
        except OSError:
            pass


def _build_wav(
    pcm_data: bytes,
    sample_rate: int = 24000,
    channels: int = 1,
    bits_per_sample: int = 16,
) -> bytes:
    """将 PCM 数据构建为标准 WAV 文件格式"""
    import struct

    byte_rate = sample_rate * channels * bits_per_sample // 8
    block_align = channels * bits_per_sample // 8
    data_size = len(pcm_data)

    header = struct.pack(
        "<4sI4s4sIHHIIHH4sI",
        b"RIFF",
        36 + data_size,
        b"WAVE",
        b"fmt ",
        16,           # fmt chunk size
        1,            # audio format (PCM)
        channels,
        sample_rate,
        byte_rate,
        block_align,
        bits_per_sample,
        b"data",
        data_size,
    )
    return header + pcm_data


def _pcm_to_wav(
    pcm_data: bytes,
    sample_rate: int = 24000,
    channels: int = 1,
    bits_per_sample: int = 16,
) -> bytes:
    """将原始 PCM 数据包装为 WAV 格式（流式模式可能用到）。"""
    import struct

    byte_rate = sample_rate * channels * bits_per_sample // 8
    block_align = channels * bits_per_sample // 8
    data_size = len(pcm_data)
    header_size = 44

    header = struct.pack(
        "<4sI4s4sIHHIIHH4sI",
        b"RIFF",
        header_size + data_size - 8,
        b"WAVE",
        b"fmt ",
        16,                # fmt chunk size
        1,                 # audio format (PCM)
        channels,
        sample_rate,
        byte_rate,
        block_align,
        bits_per_sample,
        b"data",
        data_size,
    )
    return header + pcm_data
