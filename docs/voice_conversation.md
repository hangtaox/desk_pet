# 实时语音对话功能需求文档

> 最后更新：2026-06-12

## 1. 功能概述

在现有文字聊天基础上，新增实时语音对话能力。用户通过麦克风说话 → AI 用语音回复。

## 2. 技术路线

采用 **Pipeline 模式**（非实时 API 模式）：

```
麦克风 → VAD检测 → ASR(语音转文字) → LLM(文字生成) → 句子切分 → TTS(文字转语音) → 播放
```

原因：当前 LLM 使用的是 DeepSeek（纯文本模型），不支持多模态实时 API。

参考项目：D:\neko — 用的是 Qwen Omni / OpenAI Realtime 等多模态实时 API，延迟更低（~1-2s vs 我们的 ~3-5s）。

## 3. 架构约束

遵循项目三层架构：
- **`/utils`** — 通用工具函数（麦克风、ASR、句子切分），无状态
- **`/service`** — TTS 处理流程，音频缓存等
- **`/controller`** — 语音对话流程控制，协调各模块
- **`/ui`** — 前端交互（按住说话 / 点击录音）

## 4. 分阶段任务

### 任务 1：工具函数 `utils/` ✅ 完成
- [x] `utils/audio_capture.py` — 麦克风录音 + VAD 静音检测
- [x] `utils/speech_to_text.py` — 语音转文字（`qwen3-asr-flash`，官方推荐短音频性价比最高）
- [x] `utils/sentence_splitter.py` — 按标点/语义切分文本 + 情绪检测

### 任务 2：TTS 处理 `service/` ✅ 完成
- [x] `service/tts/tts_worker.py` — 后台工作线程，逐句调用 TTS，检查缓存，情绪→参数映射
- [x] `service/tts/tts_cache.py` — 会话级内存缓存，按 (text+voice_id) 去重
- [x] `service/tts/test_tts_flow.py` — 测试脚本，验证缓存命中 + Worker 流程

### 任务 3：控制器 `controller/` ✅ 完成

- [x] `controller/voice_controller.py` — 串联全流程：录音→ASR→LLM→切句→TTS→播放
- [x] 中断处理：`cancel()` 停止录音/取消TTS/清空播放队列
- [x] 两种交互模式映射：hold→manual, click→auto
- [x] 本地测试入口：启动本地 Flask + SQLite + 完整连线

### 任务 4：UI 适配 `ui/` ✅ 完成
- [x] `ui/chat/voice_input.py` — RecordButton 录音按钮组件（支持按住/点击两种模式）
- [x] `ui/chat/ui_qt.py` — Voice 模式切换：隐藏文本输入 → 显示录音按钮 + 模式切换
- [x] 录音状态指示（idle: 绿色"按住说话" / recording: 红色"录音中…"）

## 5. 关键设计决策

| 决策 | 选择 | 原因 |
|------|------|------|
| ASR 服务 | DashScope Paraformer | 与 TTS 共用 API Key，中文识别好 |
| VAD 方案 | RMS 能量阈值 | 简单可靠，无需额外依赖 |
| 音频缓存 | 会话级内存缓存 | 避免磁盘膨胀，同会话去重即可 |
| 录音交互 | 按住说话 + 点击录音 都支持 | 用户两种都想要 |
| 播放方式 | QMediaPlayer 逐句播放 | 已有实现，复用 VoiceBubble |

## 6. API 依赖

- **DashScope Paraformer**：`https://dashscope.aliyuncs.com/api/v1/services/audio/asr/asr`
- **DashScope TTS**（已有）：`https://dashscope.aliyuncs.com/api/v1/services/aigc/multimodal-generation/generation`
- **DeepSeek LLM**（已有）：`https://api.deepseek.com`

## 7. Neko 参考要点

1. VAD 用静音持续时间判断（静音 > 1~1.5s 视为说完）
2. 音频全链路 16kHz 单声道 PCM
3. 播放队列用逐个 `source.onended` 链式触发下一句
4. 中断时同时清理播放队列 + 取消进行中的 HTTP 请求
5. Neko 有 RNNoise 降噪 + AGC，我们第一期先不做，后续可加
