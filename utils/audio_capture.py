"""
麦克风录音 + VAD 静音检测

支持两种交互模式：
  1. 按住说话（manual）：start() 开始录音，stop() 停止并返回音频
  2. 点击录音 + 自动结束（auto）：start() 开始，VAD 检测到静音后自动停止

音频格式：16kHz, 单声道, 16-bit PCM, WAV 封装

VAD 原理：
  - 实时计算音频帧的 RMS 能量
  - 能量持续低于阈值超过静音时长 → 判定用户说完
  - 阈值和静音时长均可配置

设备选择：
  默认自动查找 DirectSound 输入设备（Windows 上 MME 驱动在部分机型返回静音）。
  也可通过 input_device_index 参数手动指定。
"""

import io
import struct
import threading
import time
import wave
from collections import deque
from typing import Callable, Optional

import pyaudio
from utils.logger import logger


# ==================== 设备自动检测 ====================

def find_working_input_device(pa=None) -> Optional[int]:
    """
    查找第一个可工作的输入设备（优先 DirectSound API）。

    Windows 部分机型上，MME 驱动的麦克风会返回全零的静音数据，
    DirectSound 驱动则能正常采集。此函数按优先级查找：
      1. DirectSound + 有输入通道
      2. WASAPI + 有输入通道（作为备选）
      3. MME + 有输入通道（最后兜底）

    Returns:
        设备索引，如果没找到任何设备则返回 None
    """
    owned = pa is None
    if owned:
        pa = pyaudio.PyAudio()

    try:
        # 优先级：DirectSound > WASAPI > MME
        # 在同级 API 下优先选择带有"麦克风"或"Microphone"的设备名
        for api_name in ("Windows DirectSound", "Windows WASAPI", "MME"):
            best = None
            for i in range(pa.get_device_count()):
                info = pa.get_device_info_by_index(i)
                if info["maxInputChannels"] <= 0:
                    continue
                try:
                    host_api = pa.get_host_api_info_by_index(info["hostApi"])
                except Exception:
                    continue
                if host_api["name"] == api_name:
                    name_lower = info["name"].lower()
                    # 排除立体声混音和扬声器回采设备
                    if any(kw in name_lower for kw in
                           ("立体声混音", "stereo mix", "扬声器", "speaker",
                            "声音映射器", "sound mapper", "捕获驱动程序", "capture driver")):
                        continue
                    if best is None:
                        best = i
                    # 优先选名称含"麦克风"或"microphone"或"阵列"的设备
                    if any(kw in name_lower for kw in
                           ("麦克风", "microphone", "阵列", "array", "mic ")):
                        best = i
                        break
            if best is not None:
                if owned:
                    pa.terminate()
                return best

        # 兜底：返回第一个有输入通道的设备
        for i in range(pa.get_device_count()):
            if pa.get_device_info_by_index(i)["maxInputChannels"] > 0:
                if owned:
                    pa.terminate()
                return i

        # 理论不可达，但兜底用系统默认
        try:
            default = pa.get_default_input_device_info()
            idx = default["index"]
        except Exception:
            idx = None

        if owned:
            pa.terminate()
        return idx

    finally:
        if owned and pa is not None:
            try:
                pa.terminate()
            except Exception:
                pass


# ==================== 默认参数 ====================

DEFAULT_SAMPLE_RATE = 16000       # 采样率（16kHz 是 ASR 通用标准）
DEFAULT_CHANNELS = 1              # 单声道
DEFAULT_CHUNK_SIZE = 480          # 每帧采样数（16kHz 下 = 30ms）
DEFAULT_FORMAT = pyaudio.paInt16  # 16-bit PCM
DEFAULT_SILENCE_THRESHOLD = 400   # RMS 静音阈值（Int16 下经验值）
DEFAULT_SILENCE_DURATION = 1.2    # 静音持续多少秒认为说话结束
DEFAULT_MAX_RECORD_SECONDS = 30   # 最长录音时长（防止误触无限录音）


# ==================== 录音器 ====================

class AudioRecorder:
    """
    麦克风录音器，内置 VAD 静音检测。

    用法（按住说话模式）：
        rec = AudioRecorder(mode="manual")
        rec.start()
        time.sleep(3)  # 用户说话
        wav_bytes = rec.stop()

    用法（点击录音 + VAD 自动结束）：
        rec = AudioRecorder(mode="auto", silence_duration=1.2)
        rec.on_silence_detected = lambda: logger.info("用户说完了")
        rec.start()
        # ... VAD 自动检测静音并停止 ...
        wav_bytes = rec.get_audio()

    运行时状态：
        rec.is_recording  → 是否正在录音
        rec.is_speaking   → 当前是否检测到说话声音
    """

    def __init__(
        self,
        mode: str = "auto",
        sample_rate: int = DEFAULT_SAMPLE_RATE,
        channels: int = DEFAULT_CHANNELS,
        chunk_size: int = DEFAULT_CHUNK_SIZE,
        silence_threshold: int = DEFAULT_SILENCE_THRESHOLD,
        silence_duration: float = DEFAULT_SILENCE_DURATION,
        max_record_seconds: float = DEFAULT_MAX_RECORD_SECONDS,
        on_vad_change: Optional[Callable[[bool], None]] = None,
        input_device_index: Optional[int] = None,
    ):
        """
        Args:
            mode: "manual"（按住说话）或 "auto"（VAD 自动结束）
            sample_rate: 采样率，默认 16000
            channels: 声道数，默认 1（单声道）
            chunk_size: 每帧采样数
            silence_threshold: RMS 能量阈值，低于此值视为静音
            silence_duration: 持续静音多少秒后触发自动停止（仅 auto 模式）
            max_record_seconds: 最长录音时长
            on_vad_change: 说话状态变化回调，参数 is_speaking: bool
            input_device_index: PyAudio 输入设备索引。
                默认 None → 自动查找 DirectSound 设备（修复部分 Win11 机型 MME 静音问题）。
                传 -1 强制使用系统默认设备。
        """
        if mode not in ("manual", "auto"):
            raise ValueError(f"mode 必须是 'manual' 或 'auto'，收到: {mode}")

        self._mode = mode
        self._sample_rate = sample_rate
        self._channels = channels
        self._chunk_size = chunk_size
        self._silence_threshold = silence_threshold
        self._silence_duration = silence_duration
        self._max_record_seconds = max_record_seconds
        self._on_vad_change = on_vad_change

        # 内部状态
        self._audio = pyaudio.PyAudio()

        # 设备选择
        if input_device_index is not None and input_device_index >= 0:
            self._input_device_index = input_device_index
        else:
            self._input_device_index = find_working_input_device(self._audio)
        if self._input_device_index is not None:
            info = self._audio.get_device_info_by_index(self._input_device_index)
            logger.info(f"[AudioRecorder] 使用设备 [{self._input_device_index}] {info['name']}")

        self._stream: Optional[pyaudio.Stream] = None
        self._thread: Optional[threading.Thread] = None
        self._lock = threading.Lock()

        self._frames: list[bytes] = []
        self._is_recording = False
        self._is_speaking = False
        self._should_stop = False  # 外部请求停止标志

        # VAD 状态机
        self._silence_start_time: Optional[float] = None

        # 音频缓冲区（线程安全）
        self._audio_buffer: deque[bytes] = deque()
        self._total_bytes = 0

    # ── 公开属性 ──────────────────────────────────

    @property
    def is_recording(self) -> bool:
        return self._is_recording

    @property
    def is_speaking(self) -> bool:
        return self._is_speaking

    @property
    def mode(self) -> str:
        return self._mode

    # ── 录音控制 ──────────────────────────────────

    def start(self) -> None:
        """开始录音。如果已经在录音中，静默忽略。"""
        if self._is_recording:
            return

        self._reset_state()
        self._is_recording = True

        # 打开麦克风流
        self._stream = self._audio.open(
            format=DEFAULT_FORMAT,
            channels=self._channels,
            rate=self._sample_rate,
            input=True,
            input_device_index=self._input_device_index,
            frames_per_buffer=self._chunk_size,
        )

        # 启动后台采集线程
        self._thread = threading.Thread(target=self._record_loop, daemon=True)
        self._thread.start()

    def stop(self) -> bytes:
        """
        停止录音，返回 WAV 格式音频字节。

        Returns:
            WAV 格式的音频数据（16kHz, mono, 16-bit PCM）
            如果没有录到任何数据，返回空 bytes
        """
        if not self._is_recording:
            return self._get_wav_bytes()

        self._should_stop = True
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=2.0)

        self._finalize_stream()
        return self._get_wav_bytes()

    def cancel(self) -> None:
        """取消录音，丢弃已录制的数据。"""
        if not self._is_recording:
            return

        self._should_stop = True
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=2.0)

        self._finalize_stream()
        with self._lock:
            self._frames.clear()
            self._audio_buffer.clear()
            self._total_bytes = 0

    # ── 音频导出 ──────────────────────────────────

    def get_audio(self) -> bytes:
        """获取已录制的 WAV 音频字节（不停止录音）。"""
        return self._get_wav_bytes()

    def get_audio_duration(self) -> float:
        """获取已录制音频的时长（秒）。"""
        with self._lock:
            total_samples = self._total_bytes // (self._channels * 2)  # 16-bit = 2 bytes
        return total_samples / self._sample_rate if self._sample_rate > 0 else 0.0

    # ── 资源释放 ──────────────────────────────────

    def close(self) -> None:
        """释放音频资源，不再使用此实例。"""
        if self._is_recording:
            self.stop()
        if self._audio:
            self._audio.terminate()
            self._audio = None

    def __del__(self):
        try:
            self.close()
        except Exception:
            pass

    # ═══════════════════════════════════════════════
    # 内部实现
    # ═══════════════════════════════════════════════

    def _reset_state(self):
        self._frames = []
        self._is_speaking = False
        self._should_stop = False
        self._silence_start_time = None
        self._audio_buffer.clear()
        self._total_bytes = 0

    def _finalize_stream(self):
        self._is_recording = False
        if self._stream:
            try:
                self._stream.stop_stream()
                self._stream.close()
            except Exception:
                pass
            self._stream = None

    def _record_loop(self):
        """后台录音主循环（在独立线程中运行）。"""
        start_time = time.time()

        while not self._should_stop:
            try:
                chunk = self._stream.read(self._chunk_size, exception_on_overflow=False)
            except Exception as e:
                logger.error(f"[AudioRecorder] 读取音频帧失败: {e}")
                break

            # 存储音频数据
            with self._lock:
                self._frames.append(chunk)
                self._total_bytes += len(chunk)

            # VAD 检测
            rms = self._calc_rms(chunk)
            is_currently_speaking = rms > self._silence_threshold

            if is_currently_speaking != self._is_speaking:
                self._is_speaking = is_currently_speaking
                if self._on_vad_change:
                    self._on_vad_change(self._is_speaking)

            # auto 模式：追踪静音持续时间
            if self._mode == "auto":
                if is_currently_speaking:
                    self._silence_start_time = None
                else:
                    if self._silence_start_time is None:
                        self._silence_start_time = time.time()
                    elif time.time() - self._silence_start_time >= self._silence_duration:
                        # 静音超过阈值，自动停止（但要确保至少说了一点话）
                        if self._total_bytes > 0:
                            break

            # 最长录音保护
            if time.time() - start_time >= self._max_record_seconds:
                break

    @staticmethod
    def _calc_rms(pcm_chunk: bytes) -> float:
        """计算 16-bit PCM 数据的 RMS 能量。"""
        if len(pcm_chunk) < 2:
            return 0.0

        # 解析为 Int16 采样值
        count = len(pcm_chunk) // 2
        samples = struct.unpack(f"<{count}h", pcm_chunk)

        # RMS = sqrt(mean(sample^2))
        sum_squares = sum(s * s for s in samples)
        return (sum_squares / count) ** 0.5

    def _get_wav_bytes(self) -> bytes:
        """将录制的 PCM 帧封装为 WAV 格式。"""
        with self._lock:
            if not self._frames:
                return b""
            pcm_data = b"".join(self._frames)

        buf = io.BytesIO()
        with wave.open(buf, "wb") as wf:
            wf.setnchannels(self._channels)
            wf.setsampwidth(2)  # 16-bit = 2 bytes
            wf.setframerate(self._sample_rate)
            wf.writeframes(pcm_data)

        return buf.getvalue()


# ==================== 简短测试 ====================

if __name__ == "__main__":
    print("=== 测试：按住说话模式（3秒录音）===")
    rec = AudioRecorder(mode="manual")
    print("开始录音，请说话...")
    rec.start()
    time.sleep(3)
    wav_bytes = rec.stop()
    print(f"录制完成，音频大小: {len(wav_bytes)} bytes")
    rec.close()

    print("\n=== 测试：VAD 自动模式（说几句话然后停下）===")
    rec = AudioRecorder(mode="auto", silence_duration=1.0)

    def on_vad(speaking):
        print(f"  {'🔊 说话中' if speaking else '🔇 静音'}")

    rec._on_vad_change = on_vad
    print("开始录音，请说话（停下 1 秒后自动结束）...")
    rec.start()

    # 等待自动结束，最多等 10 秒
    timeout = 10
    for _ in range(timeout * 10):
        if not rec.is_recording:
            break
        time.sleep(0.1)

    wav_bytes = rec.get_audio()
    print(f"录制完成，音频大小: {len(wav_bytes)} bytes, 时长: {rec.get_audio_duration():.1f}s")
    rec.close()
