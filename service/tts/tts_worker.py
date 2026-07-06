"""
TTS 合成工作线程

在后台线程中逐句调用 TTS API，不阻塞 UI。
支持缓存检查、取消合成。
TTS 参数由外部传入（通常由 tts_param_generator 通过 LLM 生成）。

用法：
    worker = TTSWorker(sentences, tts_params, voice_id, api_key="...")
    worker.sentence_done.connect(on_sentence_ready)
    worker.all_done.connect(on_all_finished)
    worker.start()
"""

import os
import tempfile
from typing import List, Dict, Optional

from PyQt5.QtCore import QThread, pyqtSignal

from service.tts.tts_service import synthesize
from service.tts.tts_cache import TTSCache, get_global_cache


class TTSWorker(QThread):
    """
    后台 TTS 合成线程。

    按顺序处理句子列表，每完成一句发出 sentence_done 信号。
    """

    sentence_done = pyqtSignal(int, str, str)   # (index, audio_path, text)
    all_done = pyqtSignal()                     # 全部完成
    error_occurred = pyqtSignal(int, str)        # (index, error_msg)

    def __init__(
        self,
        sentences: List[str],
        tts_params: List[Dict[str, object]],
        voice_id: str,
        api_key: Optional[str] = None,
        output_dir: Optional[str] = None,
        cache: Optional[TTSCache] = None,
    ):
        """
        Args:
            sentences: 句子文本列表，如 ["你好！", "今天天气真好。"]
            tts_params: 每句的 TTS 参数，由 tts_param_generator 生成。
                        每项 {"speech_rate": float, "pitch_rate": float,
                               "volume": int, "language_type": str|None,
                               "instructions": str|None}
                        长度必须与 sentences 一致。
            voice_id: 克隆音色 ID
            api_key: 百炼 API Key
            output_dir: 输出目录，默认系统临时目录
            cache: TTS 缓存实例
        """
        super().__init__()
        self._sentences = sentences
        self._tts_params = tts_params
        self._voice_id = voice_id
        self._api_key = api_key
        self._output_dir = output_dir or tempfile.mkdtemp(prefix="deskpet_tts_")
        self._cache = cache or get_global_cache()
        self._cancelled = False

        # 补齐参数（如果 sentences 比 params 多）
        while len(self._tts_params) < len(self._sentences):
            self._tts_params.append({
                "speech_rate": 1.0, "pitch_rate": 1.0, "volume": 50,
                "language_type": None, "instructions": None,
            })

    # ── 线程主逻辑 ──

    def run(self):
        os.makedirs(self._output_dir, exist_ok=True)

        for i, text in enumerate(self._sentences):
            if self._cancelled:
                break

            text = text.strip()
            if not text:
                continue

            params = self._tts_params[i] if i < len(self._tts_params) else {}
            try:
                audio_path = self._synthesize_one(i, text, params)
                if audio_path:
                    self.sentence_done.emit(i, audio_path, text)
            except Exception as e:
                self.error_occurred.emit(i, f"TTS 合成失败 [{text[:20]}…]: {e}")

        self.all_done.emit()

    # ── 公开控制 ──

    def cancel(self):
        self._cancelled = True

    def cleanup(self):
        if os.path.exists(self._output_dir):
            import shutil
            try:
                shutil.rmtree(self._output_dir)
            except Exception:
                pass

    # ── 内部 ──

    def _synthesize_one(self, index: int, text: str, params: Dict[str, object]) -> Optional[str]:
        """合成单句，先查缓存再调 API，返回文件路径"""
        # 1. 查缓存
        cached = self._cache.get(text, self._voice_id)
        if cached is not None:
            return self._save_to_file(index, text, cached)

        # 2. 从 LLM 生成的参数中提取
        speech_rate = float(params.get("speech_rate", 1.0))
        pitch_rate = params.get("pitch_rate")
        if pitch_rate is not None:
            pitch_rate = float(pitch_rate)
        volume = params.get("volume")
        if volume is not None:
            volume = int(volume)
        language_type = params.get("language_type") or None
        instructions = params.get("instructions") or None

        # 限制范围
        speech_rate = max(0.5, min(2.0, speech_rate))

        # 3. 调用 TTS API
        wav_data = synthesize(
            text=text,
            voice_id=self._voice_id,
            api_key=self._api_key,
            speech_rate=speech_rate,
            pitch_rate=pitch_rate,
            volume=volume,
            language_type=language_type,
            instructions=instructions,
        )

        # 4. 写入缓存
        self._cache.put(text, self._voice_id, wav_data)

        # 5. 保存文件
        return self._save_to_file(index, text, wav_data)

    def _save_to_file(self, index: int, text: str, wav_data: bytes) -> str:
        safe_name = text[:8].replace("/", "").replace("\\", "").replace(" ", "_")
        filename = f"{index:02d}_{safe_name}.wav"
        filepath = os.path.join(self._output_dir, filename)
        with open(filepath, "wb") as f:
            f.write(wav_data)
        return filepath
