#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ASR 语音识别测试 — 用已有参考音频文件，使用 DashScope 官方 SDK

用法：
    conda run -p D:/anaconda3/envs/wechat python test_asr.py
"""

import os, sys
PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, PROJECT_ROOT)

TEST_AUDIO = os.path.join(
    PROJECT_ROOT, 'assets', 'tts',
    '【默认】哇，你做点心的手艺很不一般啊！去祭典上摆摊的话，肯定会成为最热门的那一个吧！.wav'
)


def main():
    from utils.config_loader import get_asr_config
    cfg = get_asr_config()
    api_key = cfg.get('api_key', '')
    model = cfg.get('model', 'paraformer-realtime-v2')

    if not api_key:
        print('[FATAL] 未配置 asr.api_key')
        return
    if not os.path.exists(TEST_AUDIO):
        print(f'[FATAL] 测试音频不存在: {TEST_AUDIO}')
        return

    print('=' * 60)
    print('  ASR 语音识别测试 (DashScope SDK)')
    print(f'  模型: {model}')
    print(f'  音频: {os.path.basename(TEST_AUDIO)}')
    print(f'  大小: {os.path.getsize(TEST_AUDIO)} bytes')
    print('=' * 60)

    from utils.speech_to_text import speech_to_text_from_file

    print(f'\n调用 {model} ...')
    try:
        result = speech_to_text_from_file(TEST_AUDIO, api_key=api_key, model=model)
        if result:
            print(f'\n  [OK] 识别成功!')
            print(f'  识别结果: "{result}"')
        else:
            print(f'\n  [FAIL] 返回空结果')
    except Exception as e:
        import traceback
        print(f'\n  [FAIL] {type(e).__name__}: {e}')
        traceback.print_exc()


if __name__ == '__main__':
    main()
