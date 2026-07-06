"""
语音对话控制器

串联全流程：录音 → ASR → LLM → 切句 → TTS → 播放

用法：
    from controller.voice_controller import VoiceController

    vc = VoiceController(chat_service, voice_id)
    vc.voice_text_ready.connect(on_asr_result)       # ASR 文本
    vc.voice_ai_text_ready.connect(on_ai_response)   # AI 回复文本
    vc.voice_audio_ready.connect(on_audio_file)      # 单句音频就绪
    vc.voice_all_done.connect(on_finished)           # 全部完成

    # 按住说话模式
    vc.start_recording()
    # ... 用户松手 ...
    vc.stop_recording()

    # 点击录音模式（VAD 自动结束，也走 stop_recording）
"""

import os
import threading
from typing import Optional
from utils.logger import logger

from PyQt5.QtCore import QObject, pyqtSignal

from utils.audio_capture import AudioRecorder
from utils.speech_to_text import speech_to_text

from service.chat.chat_service import ChatService
from service.tts.tts_worker import TTSWorker
from service.tts.tts_cache import get_global_cache, reset_global_cache


from service.tts.tts_param_generator import generate_tts_params
from service.tts.tts_service import concat_wav_files


class VoiceController(QObject):
    """
    语音对话流程控制器。

    负责协调：
      麦克风 → ASR → LLM(ChatService) → 切句 → TTS → 播放队列

    两种录音模式由 AudioRecorder 内部支持：
      - "hold"（按住说话）：外部调用 start/stop
      - "auto"（VAD 自动）：启动后静音超时自动停止
    """

    # ── 信号 ──
    voice_text_ready = pyqtSignal(str)       # ASR 识别文本就绪
    voice_ai_text_ready = pyqtSignal(str)    # AI 回复文本就绪
    voice_audio_ready = pyqtSignal(str, int) # 单句音频就绪 (audio_path, index)
    voice_merged_audio = pyqtSignal(str)     # 合并后的完整音频就绪 (merged_audio_path)
    voice_all_done = pyqtSignal()            # 全部流程完成（含播放）
    voice_error = pyqtSignal(str)            # 错误信息
    recording_state_changed = pyqtSignal(bool)  # 录音状态变化

    # UI 模式名 → AudioRecorder 模式名
    _MODE_MAP = {"hold": "manual", "click": "auto"}

    def __init__(
        self,
        chat_service: Optional[ChatService] = None,
        voice_id: Optional[str] = None,
        api_key: Optional[str] = None,
        user_id: int = 1,
        character_key: str = "yoimiya",
        recorder_mode: str = "hold",
    ):
        """
        Args:
            chat_service: ChatService 实例（用于调用 LLM），不传则自动创建
            voice_id: TTS 克隆音色 ID
            api_key: 百炼 API Key（ASR + TTS 共用）
            user_id: 用户 ID
            character_key: 角色标识
            recorder_mode: 录音模式，"hold"（按住说话）或 "click"（点击录音）
        """
        super().__init__()
        self._chat_service = chat_service or ChatService()
        self._voice_id = voice_id
        self._api_key = api_key
        self._user_id = user_id
        self._character_key = character_key

        # 录音器（UI 模式和 AudioRecorder 模式名不同，做映射）
        ar_mode = self._MODE_MAP.get(recorder_mode, "manual")
        self._recorder = AudioRecorder(mode=ar_mode)

        # TTS 工作线程（可被取消）
        self._tts_worker: Optional[TTSWorker] = None

        # 处理线程（ASR + LLM + 切句）
        self._process_thread: Optional[threading.Thread] = None

        # 播放队列
        self._playback_queue: list[str] = []
        self._playback_index = 0
        self._cancelled = False

    # ── 公开 API ──

    def set_voice_id(self, voice_id: str):
        self._voice_id = voice_id

    def set_recorder_mode(self, mode: str):
        """切换录音模式 "hold" / "click" """
        if self._recorder.is_recording:
            return
        ar_mode = self._MODE_MAP.get(mode, "manual")
        self._recorder = AudioRecorder(mode=ar_mode)

    @property
    def is_recording(self) -> bool:
        return self._recorder.is_recording

    @property
    def is_processing(self) -> bool:
        return (self._process_thread is not None
                and self._process_thread.is_alive())

    def start_recording(self):
        """开始录音"""
        if self._recorder.is_recording:
            return
        self._cancelled = False
        self._recorder.start()
        self.recording_state_changed.emit(True)

    def stop_recording(self):
        """停止录音并开始处理"""
        if not self._recorder.is_recording:
            return

        wav_bytes = self._recorder.stop()
        self.recording_state_changed.emit(False)

        if not wav_bytes or len(wav_bytes) < 1000:
            self.voice_error.emit("录音太短，请重试")
            return

        # 后台线程处理：ASR → LLM → 切句 → TTS
        self._process_thread = threading.Thread(
            target=self._process_voice_pipeline,
            args=(wav_bytes,),
            daemon=True,
        )
        self._process_thread.start()

    def cancel(self):
        """取消当前操作（录音 / 处理 / TTS / 播放）"""
        self._cancelled = True

        # 取消录音
        if self._recorder.is_recording:
            self._recorder.cancel()
            self.recording_state_changed.emit(False)

        # 取消 TTS 合成
        if self._tts_worker and self._tts_worker.isRunning():
            self._tts_worker.cancel()

        # 清空播放队列
        self._playback_queue.clear()
        self._playback_index = 0

    def next_audio(self) -> Optional[str]:
        """
        获取播放队列中的下一个音频文件路径。
        调用方（UI）播放完一句后调用此方法取下一句。
        返回 None 表示队列播完。

        用法：
            path = vc.next_audio()
            if path:
                player.setMedia(QMediaContent(QUrl.fromLocalFile(path)))
                player.play()
            else:
                vc.voice_all_done.emit()
        """
        if self._playback_index < len(self._playback_queue):
            path = self._playback_queue[self._playback_index]
            self._playback_index += 1
            return path
        return None

    def reset_session(self):
        """重置当前会话（清缓存 + 取消进行中任务）"""
        self.cancel()
        reset_global_cache()

    # ═══════════════════════════════════════════════
    # 内部流水线
    # ═══════════════════════════════════════════════

    def _process_voice_pipeline(self, wav_bytes: bytes):
        """
        完整语音处理流水线（在后台线程中运行）。
        步骤：ASR → LLM → 切句 → LLM生成TTS参数 → TTS合成
        """
        try:
            # ── 1. ASR ──
            if self._cancelled:
                return
            text = speech_to_text(wav_bytes, api_key=self._api_key)
            if not text:
                self.voice_error.emit("没有识别到语音，请重试")
                return
            self.voice_text_ready.emit(text)

            # ── 2. LLM 聊天 ──
            if self._cancelled:
                return
            result = self._chat_service.send_message(
                user_id=self._user_id,
                character_key=self._character_key,
                content=text,
                msg_type="voice",
            )
            if not result or result.get("status") != "success":
                self.voice_error.emit("AI 回复失败，请检查后端服务")
                return

            ai_text = result["ai_message"]["content"]
            self.voice_ai_text_ready.emit(ai_text)

            # ── 3. LLM 切句 + 生成 TTS 参数（一次性完成）──
            if self._cancelled:
                return
            result = generate_tts_params(
                full_text=ai_text,
                character_key=self._character_key,
            )
            if not result:
                self.voice_error.emit("TTS 参数生成失败")
                return
            sentence_texts = [r["text"].strip() for r in result if r.get("text", "").strip()]
            if not sentence_texts:
                self.voice_error.emit("AI 回复为空")
                return

            # ── 4. TTS 合成 ──
            if self._cancelled:
                return
            self._tts_worker = TTSWorker(
                sentences=sentence_texts,
                tts_params=result,
                voice_id=self._voice_id,
                api_key=self._api_key,
            )
            self._tts_worker.sentence_done.connect(self._on_sentence_tts_done)
            self._tts_worker.all_done.connect(self._on_all_tts_done)
            self._tts_worker.error_occurred.connect(self._on_tts_error)
            self._tts_worker.start()

        except Exception as e:
            self.voice_error.emit(f"语音处理异常: {e}")

    def _on_sentence_tts_done(self, index: int, audio_path: str, text: str):
        """TTS 单句完成：加入播放队列，通知 UI"""
        # 确保队列足够长
        while len(self._playback_queue) <= index:
            self._playback_queue.append("")
        self._playback_queue[index] = audio_path
        self.voice_audio_ready.emit(audio_path, index)

    def _on_all_tts_done(self):
        """TTS 全部合成完成 → 合并音频 → 清理临时文件 → 发出合并信号"""
        # 过滤掉可能的空位（某句失败导致队列有空洞）
        audio_files = [p for p in self._playback_queue if p]
        self._playback_queue = []
        self._playback_index = 0

        if not audio_files:
            self.voice_all_done.emit()
            return

        # 合并所有音频到一个文件
        try:
            merged_dir = self._tts_worker._output_dir if self._tts_worker else None
            merged_path = os.path.join(merged_dir, "merged_response.wav") if merged_dir else os.path.join(
                os.path.dirname(audio_files[0]), "merged_response.wav"
            )
            merged_path = concat_wav_files(audio_files, merged_path)
            self.voice_merged_audio.emit(merged_path)
        except Exception as e:
            logger.error(f"[VoiceController] 音频合并失败: {e}")
            # 降级：如果合并失败，仍然发出第一段音频
            if audio_files:
                self.voice_merged_audio.emit(audio_files[0])

    def _on_tts_error(self, index: int, error_msg: str):
        """TTS 单句合成失败"""
        logger.error(f"[VoiceController] TTS 句子 {index} 失败: {error_msg}")
        # 不中断流程，继续处理其他句子
