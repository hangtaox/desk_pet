#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TTS 完整链路对比测试 — LLM 切句 + 参数生成

A) 不切分：LLM 判参 → 整段一次合成
B) LLM 切分 + 逐句判参 → 逐句合成 → 拼接

用法：
    conda run -p D:/anaconda3/envs/wechat python test_tts_chain.py
"""

import os, sys, json, time, io, wave

PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, PROJECT_ROOT)

TEST_TEXT = (
    '我知道！木漏茶室最近在搞特价团子！要不要一起去？顺便…我还想让你帮我试吃新研发的"烟花弹跳团"，据说吃完以后会像烟花一样"砰"地在嘴里炸开…当然，这个只能当饭后甜点啦！'
)


def _concat_wav(audio_list: list[bytes]) -> bytes:
    if not audio_list:
        return b''
    if len(audio_list) == 1:
        return audio_list[0]
    with wave.open(io.BytesIO(audio_list[0]), 'rb') as ref:
        params = ref.getparams()
        pcm_list = [ref.readframes(ref.getnframes())]
    for data in audio_list[1:]:
        with wave.open(io.BytesIO(data), 'rb') as w:
            pcm_list.append(w.readframes(w.getnframes()))
    buf = io.BytesIO()
    with wave.open(buf, 'wb') as out:
        out.setparams(params)
        out.writeframes(b''.join(pcm_list))
    return buf.getvalue()


def main():
    from utils.config_loader import get_tts_api_config
    tts_cfg = get_tts_api_config()
    api_key = tts_cfg.get('api_key', '')
    if not api_key:
        print('[FATAL] 未配置 tts_api.api_key')
        return

    cache_path = os.path.join(
        PROJECT_ROOT, 'assets', 'tts', 'voice_cache', 'default_character.json'
    )
    voice_id = ''
    if os.path.exists(cache_path):
        with open(cache_path, 'r', encoding='utf-8') as f:
            voice_id = json.load(f).get('voice_id', '')
    if not voice_id:
        print('[FATAL] 未找到已注册的 voice_id')
        return

    out_dir = os.path.join(PROJECT_ROOT, 'output', 'tts_chain_test')
    os.makedirs(out_dir, exist_ok=True)

    from service.tts.tts_param_generator import generate_tts_params
    from service.tts.tts_service import synthesize

    print('=' * 60)
    print('  TTS 对比测试：不切分 vs LLM切分拼接')
    print('=' * 60)
    print(f'\n原文 ({len(TEST_TEXT)} 字):')
    print(f'  {TEST_TEXT}\n')

    # ═══ A: 不切分 ═══
    print('=' * 60)
    print('  A) 不切分 — 整段一次合成')
    print('=' * 60)

    print(f'\n调用 LLM 生成参数（不切分模式）...')
    t0 = time.time()
    result_a = generate_tts_params(full_text=TEST_TEXT, character_key='yoimiya')
    params_a = result_a[0] if result_a else {}
    print(f'LLM 耗时: {time.time()-t0:.1f}s')

    sr = float(params_a.get('speech_rate', 1.0))
    pr = params_a.get('pitch_rate')
    pr = float(pr) if pr is not None else None
    vol = params_a.get('volume')
    vol = int(vol) if vol is not None else None
    ins = params_a.get('instructions') or '(无)'

    print(f'  参数: speech_rate={sr}  pitch_rate={pr}  volume={vol}')
    print(f'  instructions: {ins}')

    print('合成中...')
    t0 = time.time()
    try:
        wav_a = synthesize(
            text=TEST_TEXT, voice_id=voice_id, api_key=api_key,
            speech_rate=sr, pitch_rate=pr, volume=vol, instructions=ins,
        )
        path_a = os.path.join(out_dir, 'A_no_split.wav')
        with open(path_a, 'wb') as f:
            f.write(wav_a)
        print(f'  [OK] A_no_split.wav  ({len(wav_a)} bytes, 耗时 {time.time()-t0:.1f}s)')
    except Exception as e:
        print(f'  [FAIL] {e}')
        wav_a = None
        path_a = None

    # ═══ B: LLM 切分 + 逐句合成 ═══
    print(f'\n{"=" * 60}')
    print('  B) LLM 切分 — 逐句合成再拼接')
    print('=' * 60)

    print(f'\n调用 LLM 切分 + 生成参数...')
    t0 = time.time()
    result_b = generate_tts_params(full_text=TEST_TEXT, character_key='yoimiya')
    print(f'LLM 耗时: {time.time()-t0:.1f}s')

    # 注意：这是 LLM 自己切分的结果
    if len(result_b) <= 1:
        print('  LLM 判断不需要切分，结果同 A')
        # 直接用 A 的结果
        path_b = path_a
    else:
        print(f'\n  LLM 切分为 {len(result_b)} 句:')
        for i, r in enumerate(result_b):
            print(f'  [{i}] "{r["text"]}"')

        print(f'\n{"-" * 60}')
        print('  LLM 判定的逐句参数')
        print('-' * 60)
        for i, r in enumerate(result_b):
            sr = r.get('speech_rate', 1.0)
            pr = r.get('pitch_rate', '-')
            vol = r.get('volume', 50)
            ins = r.get('instructions') or '(无)'
            print(f'\n  [{i}] sr={sr}  pr={pr}  vol={vol}')
            print(f'       "{r["text"][:50]}"')
            print(f'       {ins}')

        print(f'\n{"-" * 60}')
        print('  逐句合成')
        print('-' * 60)

        wav_parts = []
        t0 = time.time()
        for i, r in enumerate(result_b):
            text = r['text'].strip()
            sr = float(r.get('speech_rate', 1.0))
            pr = r.get('pitch_rate')
            pr = float(pr) if pr is not None else None
            vol = r.get('volume')
            vol = int(vol) if vol is not None else None
            ins = r.get('instructions') or None

            try:
                wav = synthesize(
                    text=text, voice_id=voice_id, api_key=api_key,
                    speech_rate=sr, pitch_rate=pr, volume=vol, instructions=ins,
                )
                wav_parts.append(wav)
                fname = f'B_{i:02d}.wav'
                with open(os.path.join(out_dir, fname), 'wb') as f:
                    f.write(wav)
                print(f'  [{i}] {len(wav)} bytes')
                time.sleep(0.3)
            except Exception as e:
                print(f'  [{i}] [FAIL] {e}')

        tts_time = time.time() - t0

        if wav_parts:
            merged = _concat_wav(wav_parts)
            path_b = os.path.join(out_dir, 'B_split_merged.wav')
            with open(path_b, 'wb') as f:
                f.write(merged)
            print(f'\n  拼接完成: B_split_merged.wav  ({len(merged)} bytes)')
            print(f'  TTS 合成总耗时: {tts_time:.1f}s ({len(wav_parts)} 句)')
        else:
            path_b = None

    # ═══ 汇总 ═══
    print(f'\n{"=" * 60}')
    print('  对比结果')
    print('=' * 60)
    if path_a:
        size_a = os.path.getsize(path_a) if os.path.exists(path_a) else 0
        print(f'  A) 不切分: {path_a}  ({size_a} bytes)')
    if path_b:
        size_b = os.path.getsize(path_b) if os.path.exists(path_b) else 0
        print(f'  B) LLM切分拼接: {path_b}  ({size_b} bytes)')
    print(f'\n  请对比试听两个文件，判断哪个更自然。')


if __name__ == '__main__':
    main()
