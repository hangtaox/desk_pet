#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
麦克风录音独立测试脚本（精简版）

直接获取麦克风 → 录音 → 保存 WAV 文件
不依赖任何 service / utils 模块，纯粹的 PyAudio 直调。

用法：
  D:/anaconda3/envs/wechat/python.exe test_mic.py           # 默认录音 5 秒
  D:/anaconda3/envs/wechat/python.exe test_mic.py 10        # 录音 10 秒
  D:/anaconda3/envs/wechat/python.exe test_mic.py --list    # 仅列出设备
  D:/anaconda3/envs/wechat/python.exe test_mic.py --dev=2   # 指定设备索引
"""

import os
import sys
import time
import wave
import pyaudio

# Windows 控制台 UTF-8 编码修复
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

# ── 配置 ──────────────────────────────────────────
SAMPLE_RATE = 16000        # 采样率
CHANNELS = 1               # 单声道
CHUNK_SIZE = 480           # 每帧采样数 (30ms @ 16kHz)
FORMAT = pyaudio.paInt16   # 16-bit PCM
OUTPUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "output")


def list_input_devices(pa: pyaudio.PyAudio):
    """列出所有输入设备"""
    print("\n" + "=" * 60)
    print("  可用的输入设备")
    print("=" * 60)

    found = []
    for i in range(pa.get_device_count()):
        info = pa.get_device_info_by_index(i)
        if info["maxInputChannels"] <= 0:
            continue
        try:
            api = pa.get_host_api_info_by_index(info["hostApi"])["name"]
        except Exception:
            api = "unknown"
        found.append((i, info, api))
        print(f"  [{i:2d}] {info['name']}")
        print(f"       API={api}, 输入{info['maxInputChannels']}ch, "
              f"采样率={info['defaultSampleRate']:.0f}Hz")

    if not found:
        print("  ❌ 没有找到任何输入设备！")
    else:
        try:
            default = pa.get_default_input_device_info()
            print(f"\n  系统默认输入设备: [{default['index']}] {default['name']}")
        except Exception:
            print("\n  ⚠️ 无法获取系统默认输入设备")

    print()
    return found


def pick_best_device(pa: pyaudio.PyAudio):
    """
    自动选择最合适的录音设备。
    优先 DirectSound 的麦克风设备，排除立体声混音等虚拟设备。
    """
    exclude_keywords = [
        "立体声混音", "stereo mix", "扬声器", "speaker",
        "声音映射器", "sound mapper", "捕获驱动程序", "capture driver",
    ]
    prefer_keywords = ["麦克风", "microphone", "阵列", "array", "mic "]

    # 按 API 优先级：DirectSound > WASAPI > MME
    for api_name in ("Windows DirectSound", "Windows WASAPI", "MME"):
        for i in range(pa.get_device_count()):
            info = pa.get_device_info_by_index(i)
            if info["maxInputChannels"] <= 0:
                continue
            try:
                host_api = pa.get_host_api_info_by_index(info["hostApi"])
            except Exception:
                continue
            if host_api["name"] != api_name:
                continue

            name_lower = info["name"].lower()
            if any(kw in name_lower for kw in exclude_keywords):
                continue
            if any(kw in name_lower for kw in prefer_keywords):
                return i

    # 兜底：返回第一个非排除设备
    for i in range(pa.get_device_count()):
        info = pa.get_device_info_by_index(i)
        if info["maxInputChannels"] <= 0:
            continue
        name_lower = info["name"].lower()
        if not any(kw in name_lower for kw in exclude_keywords):
            return i

    # 终极兜底
    for i in range(pa.get_device_count()):
        if pa.get_device_info_by_index(i)["maxInputChannels"] > 0:
            return i

    return None


def _try_open_stream(pa, device_index, sample_rate):
    """尝试以指定采样率打开回调流；失败返回 (None, None)。"""
    frames: list[bytes] = []

    def audio_callback(in_data, frame_count, time_info, status):
        frames.append(in_data)
        return (None, pyaudio.paContinue)

    try:
        stream = pa.open(
            format=FORMAT,
            channels=CHANNELS,
            rate=sample_rate,
            input=True,
            input_device_index=device_index,
            frames_per_buffer=CHUNK_SIZE,
            stream_callback=audio_callback,
        )
        return stream, frames
    except OSError:
        return None, None


def record_and_save(pa: pyaudio.PyAudio, device_index: int, duration: float):
    """
    用指定设备录音 duration 秒，保存为 WAV 文件。
    使用回调模式（非阻塞），避免 stream.read() 在某些 Windows 驱动上卡死。
    如果目标采样率不被设备支持，自动回退到设备原生采样率。
    返回保存的文件路径，失败返回 None。
    """
    info = pa.get_device_info_by_index(device_index)
    native_sr = int(info["defaultSampleRate"])
    try:
        api = pa.get_host_api_info_by_index(info["hostApi"])["name"]
    except Exception:
        api = "unknown"

    print(f"\n🎤 录音设备: [{device_index}] {info['name']}  (API={api})")
    print(f"   设备原生采样率: {native_sr}Hz")

    # ── 确定采样率（先测试能否打开，不实际打开流）──
    actual_rate = SAMPLE_RATE
    test_stream, _ = _try_open_stream(pa, device_index, SAMPLE_RATE)
    if test_stream is None and native_sr != SAMPLE_RATE:
        print(f"   {SAMPLE_RATE}Hz 不被设备支持，将使用原生 {native_sr}Hz")
        actual_rate = native_sr
    if test_stream is not None:
        try:
            test_stream.stop_stream()
            test_stream.close()
        except Exception:
            pass

    print(f"   实际采样率={actual_rate}Hz, 单声道, 16-bit PCM")
    print(f"   录音时长: {duration:.0f} 秒")

    # 倒计时（在打开流之前！避免倒计时期间的静音被录进去）
    for i in range(3, 0, -1):
        print(f"   {i}…", flush=True)
        time.sleep(1)
    print("🔴 录音中，请说话…", flush=True)

    stream = None
    frames = None
    try:
        # 正式开始录音
        stream, frames = _try_open_stream(pa, device_index, actual_rate)
        if stream is None:
            print("❌ 无法打开音频流")
            return None

        # 流在后台运行，主线程只负责等待
        deadline = time.time() + duration
        while time.time() < deadline and stream.is_active():
            time.sleep(0.1)

        # 停止并关闭流
        stream.stop_stream()
        stream.close()
        stream = None

        if not frames:
            print("❌ 没有采集到任何音频数据")
            return None

        pcm_data = b"".join(frames)
        real_duration = len(pcm_data) / (actual_rate * CHANNELS * 2)

        # 信号分析
        import struct
        count = len(pcm_data) // 2
        samples = struct.unpack(f"<{count}h", pcm_data)
        max_val = max(samples)
        min_val = min(samples)
        rms = (sum(s * s for s in samples) / count) ** 0.5 if count else 0

        print(f"\n📊 录音分析:")
        print(f"   实际采样率: {actual_rate}Hz")
        print(f"   总帧数: {len(frames)}")
        print(f"   数据大小: {len(pcm_data)} bytes")
        print(f"   实际时长: {real_duration:.2f} 秒")
        print(f"   采样值范围: [{min_val}, {max_val}]")
        print(f"   RMS: {rms:.1f}")

        if max_val < 100:
            print("\n⚠️  警告：音频信号非常弱，可能麦克风被禁用或静音！")
            print("   请检查 Windows 设置 → 隐私和安全性 → 麦克风")

        # 保存 WAV（用实际采样率写入文件头）
        os.makedirs(OUTPUT_DIR, exist_ok=True)
        wav_path = os.path.join(OUTPUT_DIR, "test_mic_recording.wav")
        with wave.open(wav_path, "wb") as wf:
            wf.setnchannels(CHANNELS)
            wf.setsampwidth(2)
            wf.setframerate(actual_rate)
            wf.writeframes(pcm_data)

        file_size = os.path.getsize(wav_path)
        print(f"\n💾 已保存: {wav_path}")
        print(f"   文件大小: {file_size} bytes ({file_size / 1024:.1f} KB)")
        return wav_path

    except Exception as e:
        print(f"❌ 录音失败: {e}")
        import traceback
        traceback.print_exc()
        return None

    finally:
        if stream is not None:
            try:
                if stream.is_active():
                    stream.stop_stream()
                stream.close()
            except Exception:
                pass


def main():
    # ── 解析参数 ──
    duration = 5.0       # 默认 5 秒
    device_index = 4  # None = 自动选择
    list_only = False

    for arg in sys.argv[1:]:
        if arg == "--list":
            list_only = True
        elif arg.startswith("--dev="):
            try:
                device_index = int(arg.split("=", 1)[1])
            except ValueError:
                print(f"❌ 无效设备号: {arg}")
                return 1
        else:
            try:
                duration = float(arg)
            except ValueError:
                print(f"❌ 无效参数: {arg}")
                print("用法: test_mic.py [秒数] [--list] [--dev=N]")
                return 1

    print("🎤 麦克风录音测试")
    print(f"   Python: {sys.executable}")

    # 初始化 PyAudio
    pa = pyaudio.PyAudio()
    print(f"   PyAudio 已初始化，共 {pa.get_device_count()} 个设备")

    try:
        # 列出设备
        devices = list_input_devices(pa)

        if list_only:
            return 0

        if not devices:
            print("❌ 没有可用的输入设备，无法录音")
            return 1

        # 选择设备
        if device_index is None:
            device_index = pick_best_device(pa)
            if device_index is None:
                print("❌ 无法自动选择录音设备")
                return 1

        # 验证设备可用
        try:
            info = pa.get_device_info_by_index(device_index)
            assert info["maxInputChannels"] > 0
        except Exception:
            print(f"❌ 设备 [{device_index}] 不可用")
            return 1

        # 录音并保存
        wav_path = record_and_save(pa, device_index, duration)

        if wav_path:
            print(f"\n✅ 录音测试完成！")
            print(f"   可以用任意播放器打开: {wav_path}")
            return 0
        else:
            print(f"\n❌ 录音测试失败")
            return 1

    finally:
        # ⚠️ 关键：必须 terminate 释放声卡
        pa.terminate()
        print("   PyAudio 已释放")


if __name__ == "__main__":
    sys.exit(main())
