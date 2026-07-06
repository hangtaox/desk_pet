"""
会话级 TTS 音频内存缓存

避免同一段文本在同一个对话中重复调用 TTS API。
缓存以 (text_hash + voice_id) 为 key，存 WAV 字节数据。
会话结束时调用 clear() 清空，不落盘。

用法：
    from service.tts.tts_cache import TTSCache

    cache = TTSCache()
    audio = cache.get("你好", "voice_xxx")
    if not audio:
        audio = tts_service.synthesize("你好", "voice_xxx")
        cache.put("你好", "voice_xxx", audio)
"""

import hashlib
from typing import Dict, Optional


class TTSCache:
    """会话级 TTS 内存缓存"""

    def __init__(self):
        self._cache: Dict[str, bytes] = {}
        self._hit_count = 0
        self._miss_count = 0

    def _make_key(self, text: str, voice_id: str) -> str:
        """生成缓存 key：voice_id + 文本 MD5"""
        text_hash = hashlib.md5(text.encode("utf-8")).hexdigest()[:12]
        return f"{voice_id}:{text_hash}"

    def get(self, text: str, voice_id: str) -> Optional[bytes]:
        """
        获取缓存的音频数据。

        Returns:
            WAV bytes 或 None
        """
        key = self._make_key(text, voice_id)
        data = self._cache.get(key)
        if data is not None:
            self._hit_count += 1
        else:
            self._miss_count += 1
        return data

    def put(self, text: str, voice_id: str, audio_data: bytes) -> None:
        """存入缓存"""
        key = self._make_key(text, voice_id)
        self._cache[key] = audio_data

    def clear(self) -> None:
        """清空缓存（切换会话时调用）"""
        self._cache.clear()
        self._hit_count = 0
        self._miss_count = 0

    def remove(self, text: str, voice_id: str) -> None:
        """删除某条缓存"""
        key = self._make_key(text, voice_id)
        self._cache.pop(key, None)

    # ── 统计 ──

    @property
    def size(self) -> int:
        return len(self._cache)

    @property
    def hit_rate(self) -> float:
        total = self._hit_count + self._miss_count
        if total == 0:
            return 0.0
        return self._hit_count / total

    @property
    def total_bytes(self) -> int:
        return sum(len(v) for v in self._cache.values())

    @property
    def stats(self) -> dict:
        return {
            "entries": self.size,
            "hits": self._hit_count,
            "misses": self._miss_count,
            "hit_rate": f"{self.hit_rate:.1%}",
            "memory_mb": f"{self.total_bytes / 1024 / 1024:.2f}",
        }

    def __repr__(self) -> str:
        return f"<TTSCache entries={self.size} hit_rate={self.hit_rate:.1%}>"


# ── 模块级单例（方便跨模块共用同一份缓存）──

_global_cache: Optional[TTSCache] = None


def get_global_cache() -> TTSCache:
    """获取全局 TTS 缓存单例"""
    global _global_cache
    if _global_cache is None:
        _global_cache = TTSCache()
    return _global_cache


def reset_global_cache() -> None:
    """重置全局缓存（切换会话或角色时调用）"""
    global _global_cache
    if _global_cache:
        _global_cache.clear()
    _global_cache = TTSCache()

