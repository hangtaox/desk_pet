# Desk Pet UI 互动渲染升级指南

> 版本：v1.0 | 日期：2026-06-13 | 状态：待实施

本文档梳理桌面宠物从「基础可用」到「好玩有爱」所需的 UI 互动渲染升级项。
每一项按 **当前状态 → 目标效果 → 实现路径 → 素材需求 → 预估工作量** 展开，方便按优先级逐步推进。

---

## 目录

1. [窥屏方法升级](#1-窥屏方法升级)
2. [搭话功能](#2-搭话功能)
3. [待机动画与表情系统](#3-待机动画与表情系统)
4. [聊天气泡优化](#4-聊天气泡优化)
5. [图标与缺失素材](#5-图标与缺失素材)
6. [总工作量估算](#6-总工作量估算)

---

## 1. 窥屏方法升级

### 当前状态

`service/peek_screen/peek_service.py` — 基础实现：
- 每 5 秒轮询 `pygetwindow.getActiveWindow()` 拿窗口标题
- 仅记录窗口切换事件和时长
- 窗口标题原样存储（如 `"Visual Studio Code"`、`"Google Chrome"`）

**问题**：
1. 窗口标题信息量很低 — 只知道"在用浏览器"，不知道"在看什么"
2. 没有应用分类 — 无法区分"工作"、"娱乐"、"学习"
3. 无法获取浏览器内网页标题/URL，信息密度太低，AI 很难写出有趣的日记

### 目标效果

| 层级 | 能力 | 说明 |
|------|------|------|
| L1 基础 | 窗口标题 + 进程名 | 当前已实现 |
| L2 增强 | 应用分类（工作/娱乐/学习/社交） | 本地规则匹配，无需联网 |
| L3 进阶 | 浏览器网页标题提取 | Windows 下通过 UIA/COM 拿 Chrome/Edge 标签页标题 |
| L4 深度 | 屏幕 OCR 关键词提取 | 定期截屏 + 本地 OCR 提取关键词，AI 日记更有料 |

### 实现路径

#### L2 — 应用分类（1-2h）

在 `PeekService._record_activity()` 中增加分类逻辑：

```python
# service/peek_screen/app_classifier.py（新建）

APP_CATEGORIES = {
    "code": ["Visual Studio Code", "PyCharm", "IntelliJ", "Sublime", "Vim", "Cursor"],
    "browser": ["Chrome", "Edge", "Firefox", "Brave"],
    "social": ["微信", "WeChat", "QQ", "Telegram", "Discord", "Slack"],
    "game": ["Steam", "原神", "Genshin", "League of Legends"],
    "media": ["YouTube", "Bilibili", "Netflix", "Spotify", "PotPlayer"],
    "productivity": ["Word", "Excel", "PowerPoint", "Notion", "Obsidian"],
    "terminal": ["Windows Terminal", "PowerShell", "CMD", "Terminal"],
}

def classify_window(title: str) -> str:
    for category, keywords in APP_CATEGORIES.items():
        for kw in keywords:
            if kw.lower() in title.lower():
                return category
    return "other"
```

#### L3 — 浏览器网页标题提取（3-4h）

Windows 平台通过 `uiautomation` 或 `pywin32` + COM 获取 Chrome/Edge 当前标签页标题：

```python
# service/peek_screen/browser_reader.py（新建）
import win32com.client

def get_chrome_tab_title() -> str | None:
    """通过 Shell.Application COM 获取 Chrome 当前标签页标题"""
    try:
        shell = win32com.client.Dispatch("Shell.Application")
        for window in shell.Windows():
            # 过滤 Chrome/Edge 浏览器窗口
            if "Chrome" in window.FullName or "Edge" in window.FullName:
                doc = window.Document
                if doc and doc.Title:
                    return doc.Title
    except Exception:
        pass
    return None
```

> **注意**：此方法需要浏览器窗口在前台，且部分安全软件可能拦截 COM 调用。

#### L4 — 屏幕 OCR（6-8h）

- 每 30-60 秒截取屏幕 → 用 `PaddleOCR` 或 `Tesseract` 离线 OCR → 提取关键词
- 关键词喂给 AI 写日记，效果显著提升
- 截图 **不存储、不传输**，OCR 完成后立即丢弃

### 素材需求

- 无需新素材

### 预估工作量

| 层级 | 工作量 | 难度 |
|------|--------|------|
| L2 应用分类 | 1-2h | ★☆☆ |
| L3 浏览器标题 | 3-4h | ★★☆ |
| L4 屏幕 OCR | 6-8h | ★★★ |

---

## 2. 搭话功能

### 当前状态

**未实现**。宠物只能被动响应用户在聊天窗口的输入。

### 目标效果

类似 Neko 的主动搭话 — 宠物在特定时机自动弹出气泡/打开聊天窗口说点什么：

| 触发时机 | 示例台词 |
|----------|----------|
| 用户刚登录进入桌面 | "你来啦！今天想做什么呀～" |
| 长时间在工作（编码/文档） | "已经工作 2 小时了哦，要不要休息一下？" |
| 时间触发（午饭/晚饭/深夜） | "12 点了！该吃饭啦，别饿着肚子～" |
| 切换到了游戏 | "诶，在玩游戏吗？让我也看看！" |
| 长时间发呆/闲置 | "主人是不是把我忘了…（委屈）" |
| 刚看完日记 | "怎么样，我写的日记还不错吧？" |
| 窗口被拖动 | "诶诶诶别晃我——" |

### 实现路径

#### 2.1 搭话触发器（`/controller/talk_controller.py` 新建）

```python
class TalkTrigger:
    """搭话触发器 — 根据窥屏数据和用户状态决定是否搭话"""
    
    def __init__(self, peek_service, chat_controller):
        self.peek = peek_service
        self.chat = chat_controller
        self.last_talk_time = {}       # 冷却计时
        self.cooldown_seconds = 300    # 同一类搭话至少间隔 5 分钟
        
    def check_and_talk(self):
        """主循环（由 PeekService 或独立定时器驱动）"""
        activity = self.peek.current_activity
        duration = self.peek.current_duration
        
        # 规则优先级从高到低
        triggers = [
            self._check_long_work(duration),      # 长时间工作
            self._check_meal_time(),              # 饭点
            self._check_late_night(),             # 深夜
            self._check_gaming(activity),         # 游戏
            self._check_idle(activity, duration), # 闲置
        ]
        
        for msg in triggers:
            if msg and self._can_talk(msg['type']):
                self._do_talk(msg)
                break
```

#### 2.2 搭话展示方式（两种模式）

| 模式 | 实现 | 适用场景 |
|------|------|----------|
| **桌面气泡** | 在桌宠旁弹出半透明 Tooltip，3-5 秒自动消失 | 轻度搭话（提醒休息、打招呼） |
| **聊天窗口** | 自动打开聊天窗口并发送 AI 消息 | 深度互动（讨论日记、闲聊） |

桌面气泡可在 `DeskPetWindow` 上加一个 `QLabel` 浮层实现：

```python
# ui/app/app_ui.py 中添加
class TalkBubble(QLabel):
    """搭话气泡 — 半透明圆角矩形，带淡出动画"""
    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowFlags(Qt.ToolTip | Qt.FramelessWindowHint)
        self.setStyleSheet("""
            background: rgba(255,255,255,0.9);
            border: 2px solid #FF5E5B;
            border-radius: 16px;
            padding: 12px 18px;
            font-size: 16px;
        """)
        
    def show_message(self, text: str, duration_ms: int = 4000):
        self.setText(text)
        self.adjustSize()
        self.show()
        QTimer.singleShot(duration_ms, self.fade_out)
    
    def fade_out(self):
        # 可选：加 QPropertyAnimation 淡出
        self.hide()
```

#### 2.3 搭话内容生成

- **规则模板**（简单、离线、快）：预置几十条模板 + 变量替换
- **LLM 生成**（有趣、有上下文）：调用轻量模型，用窥屏上下文生成个性化搭话

建议：先用规则模板覆盖 80% 场景，后续升级加 LLM。

### 素材需求

- 搭话气泡背景（半透明白色圆角矩形，可纯代码绘制，暂不需要图片）

### 预估工作量

| 项目 | 工作量 |
|------|--------|
| 搭话触发器 + 冷却管理 | 3-4h |
| 桌面气泡 UI | 2-3h |
| 规则模板编写（20+ 条） | 1-2h |
| LLM 搭话（可选） | 3-4h |
| **合计** | **6-13h** |

---

## 3. 待机动画与表情系统

### 当前状态

`ui/app/app_ui.py` — `DeskPetWindow`：
- 待机动画：`assets/gif/idle/idle.gif`（单一 GIF 循环播放）
- 拖动时切换到 `walk.gif`，松手恢复 idle
- 只有一个烟花动画 `firework2.gif`（目前在 ASSETS 里定义了但未使用）

**问题**：
1. 只有一个待机动画，看久了单调
2. 没有根据情景切换动画
3. 没有表情/情绪表达（表情气泡、头上冒 emoji）
4. `play_button` 玩耍按钮已放好但无功能

### 现有 GIF 素材盘点

| 路径 | 内容 | 当前是否使用 |
|------|------|-------------|
| `assets/gif/idle/idle.gif` | 待机呼吸动画 | ✅ 使用中 |
| `assets/gif/walk/walk.gif` | 行走动画 | ✅ 拖动时使用 |
| `assets/gif/turn_around.gif` | 转身动画 | 已定义但未使用 |
| `assets/gif/fireworks/1/firework.gif` | 烟花动画 v1（24帧） | ❌ 未使用 |
| `assets/gif/fireworks/2/firework2.gif` | 烟花动画 v2（13帧） | 已定义但未使用 |
| `assets/gif/wirte_diary/wirte_diary.gif` | 写日记动画 | ❌ 未使用 |

### 目标效果

#### 3.1 情景动画切换

| 情景 | 触发条件 | 播放动画 |
|------|----------|----------|
| 🧘 待机 | 用户无操作 30s+ | `idle.gif`（默认）+ 呼吸粒子 |
| 🚶 行走 | 鼠标拖拽 | `walk.gif`（已实现） |
| 📝 写日记 | 点击"偷看日记"后 | `write_diary.gif` |
| 🎆 惊喜 | 用户刚登录/回来 | `firework.gif` 随机选版本 |
| 💤 打盹 | 长时间闲置（10min+） | `idle.gif` 0.5x 倍速 + Zzz |
| 😲 被拖动 | 拖拽开始瞬间 | `turn_around.gif` 播放一次 |

#### 3.2 表情气泡

在角色头顶弹出 emoji / 小表情图片，2 秒后消失：

| 触发 | 表情 |
|------|------|
| 用户说了有趣的话 | 😆 / 💬❗ |
| 用户在玩游戏 | 🎮 |
| 深夜了 | 😴💤 |
| 日记生成完成 | ✨📖 |
| 用户刚回来 | ❤️👋 |

实现：在 `DeskPetWindow.character_gif` 上方叠加一个 `QLabel`，用 `QTimer` 控制显隐。

#### 3.3 情感倾向切换 GIF

根据用户当前活动类型，切换不同风格的待机动画：

| 用户活动 | 角色情感 | GIF 变体 |
|----------|----------|----------|
| coding | 认真脸 | 待机 + 偶尔推眼镜 |
| gaming | 兴奋 | 待机 + 偶尔跳一下 |
| social | 好奇 | 待机 + 偶尔歪头 |
| idle | 无聊 | 待机 + 偶尔叹气 |
| media | 悠闲 | 待机 + 偶尔摇摆 |

> 实现思路：不是每帧不同的 GIF，而是"主待机 GIF + 偶尔插入短 GIF（推眼镜/歪头/跳）"，用随机间隔触发。

### 实现路径

**step 1** — 扩展 `DeskPetWindow.ASSETS`，补全动画映射字典（0.5h）

**step 2** — 在 `AppController` 中增加 `switch_pet_animation(name)` 方法（1h）

**step 3** — 表情气泡组件 `EmoteBubble`（1.5h）

**step 4** — 根据窥屏分类切换动画的逻辑（2h）

### 素材需求（需要 AI 生成/手绘）

| 素材 | 数量 | 说明 |
|------|------|------|
| 推眼镜短 GIF | 1 个 | 3-4 帧，约 0.5 秒 |
| 歪头短 GIF | 1 个 | 3-4 帧 |
| 跳一下短 GIF | 1 个 | 4-5 帧 |
| 叹气短 GIF | 1 个 | 3-4 帧 |
| 摇摆短 GIF | 1 个 | 4-5 帧 |
| 挥手短 GIF | 1 个 | 4-5 帧 |
| 睡眠 Zzz GIF | 1 个 | 漂浮的 Zzz 字母动画 |
| 表情图标集 | 8-10 个 | emoji 风格小图（❤️😆🎮😴✨等） |

### 预估工作量

| 项目 | 工作量 |
|------|--------|
| 动画管理系统 | 2-3h |
| 表情气泡组件 | 1.5h |
| 情景切换逻辑 | 2-3h |
| 素材生成（AI 生图） | 4-8h（主要耗在反复调图） |
| **合计** | **9.5-15.5h** |

---

## 4. 聊天气泡优化

### 当前状态

`ui/chat/ui_qt.py` — `ChatWindow`：
- 文字气泡：`add_bubble()` 创建的 `QFrame`，样式内联在代码里
- 语音气泡：`VoiceBubble` 组件，圆角胶囊 + 播放按钮 + 进度条
- 消息列表：`QListWidget`

**问题**：
1. 文字气泡样式单一：白底 + 圆角 + 纯文字，没有"聊天气泡"的视觉层次感
2. 自己的气泡和对方的气泡区分不够明显
3. 没有头像显示在气泡旁
4. 没有时间戳显示
5. 长文本没有优雅的处理（现在直接全显示）
6. 没有"对方正在输入…"状态

### 目标效果

参考微信/Telegram/QQ 的聊天气泡：

```
┌────────────────────────────────────────────┐
│  [头像] ┌─────────────────────┐            │
│         │ 你好呀！今天天气真好～  │  14:32    │
│         └─────────────────────┘            │
│                                            │
│         ┌─────────────────────┐  [头像]    │
│         │ 是呀！我们出去玩吧！   │  14:33    │
│         └─────────────────────┘            │
└────────────────────────────────────────────┘
```

### 优化清单

| 优化项 | 说明 | 复杂度 |
|--------|------|--------|
| ✅ 头像显示 | 气泡旁显示角色/用户头像（已有素材） | ★☆ |
| ✅ 气泡尖角 | 气泡边缘加小三角指向说话者 | ★★ |
| ✅ 时间戳 | 每条消息右下角显示时间 | ★☆ |
| ✅ 气泡颜色区分 | 自己的气泡一个色，AI 的气泡另一个色 | ★☆ |
| ✅ 打字指示器 | AI 回复时显示"对方正在输入…"动画 | ★★ |
| ✅ 长文本折叠 | 超过 200 字默认折叠，点击展开 | ★☆ |
| ✅ 图片消息 | 支持发送/显示图片消息（GIF/PNG） | ★★★ |
| ✅ 表情包 | 支持发送/显示内置表情（类似微信表情） | ★★★ |
| ✅ 消息分组 | 同一人连续消息合并为一组（减少视觉割裂） | ★★ |
| ✅ 引用回复 | 支持引用某条消息回复 | ★★★ |

### 实现路径

#### 4.1 文字气泡重写（核心）

重构 `add_bubble()` 方法，用独立组件替代内联 QFrame：

```python
# ui/chat/chat_bubble.py（新建）
class ChatBubble(QFrame):
    """通用聊天气泡组件"""
    def __init__(self, text, is_self, avatar_path, timestamp, parent=None):
        # 左侧/右侧布局根据 is_self 决定
        # 气泡主体 → 圆角矩形 + 小三角（用 QPolygon 绘制）
        # 头像 → 圆形裁剪 QPixmap
        # 时间 → 灰色小字
```

#### 4.2 打字指示器

```python
class TypingIndicator(QFrame):
    """三个跳动的点，模拟对方正在输入"""
    # 三个 QLabel 圆点 + QPropertyAnimation 依次上下跳动
```

### 素材需求

- 用户头像：`assets/picture/avatar_user.png` ✅ 已有
- 角色头像：`assets/picture/avatar_yoimiya.png` ✅ 已有
- 打字指示器不需要额外素材（纯代码绘制）

### 预估工作量

| 项目 | 工作量 |
|------|--------|
| ChatBubble 组件重写 | 4-6h |
| 打字指示器 | 1-2h |
| 消息分组逻辑 | 1-2h |
| 图片消息支持 | 3-4h |
| 样式调优 | 2-3h |
| **合计** | **11-17h** |

---

## 5. 图标与缺失素材

### 现有素材完整盘点

#### ✅ 已有素材

| 类型 | 路径 | 数量 |
|------|------|------|
| 角色正视图 | `assets/picture/yimaya_01.png` ~ `03.png` | 3 张 |
| 角色三视图 | `assets/picture/生成Q版角色标准三视图.png` | 1 张 |
| 精灵图 | `assets/picture/待机-行走精灵图.png` | 1 张 |
| 聊天背景 | `assets/picture/yoimiya_bg.png` | 1 张 |
| 侧边栏背景 | `assets/picture/sidebar_bg.png` | 1 张 |
| 角色头像 | `assets/picture/avatar_yoimiya.png` | 1 张 |
| 用户头像 | `assets/picture/avatar_user.png` | 1 张 |
| 待机 GIF | `assets/gif/idle/idle.gif` | 1 个 |
| 行走 GIF | `assets/gif/walk/walk.gif` | 1 个 |
| 转身 GIF | `assets/gif/turn_around.gif` | 1 个 |
| 烟花 GIF | `assets/gif/fireworks/{1,2,3,4}/` | 4 个版本 |
| 写日记 GIF | `assets/gif/wirte_diary/wirte_diary.gif` | 1 个 |
| 日记插图 | `assets/diary/diary01~05.png` | 5 张 |
| 日记翻页视频 | `assets/diary/翻页.mp4`、`翻到空白页.mp4` | 2 个 |
| 图标 | `assets/iron/` 下 5 个 PNG | 5 个 |
| TTS 示例音频 | `assets/tts/` 下 1 个 wav | 1 个 |
| 角色设定 | `assets/character_prompts/` 下 yaml + json | 2 个 |

#### ❌ 缺失素材清单

| 缺失项 | 用途 | 建议规格 | 优先级 |
|--------|------|----------|--------|
| **应用图标** | 桌面宠物任务栏/托盘图标 | `.ico` 256/128/64/32/16 多尺寸 | 🔴 高 |
| **应用图标 PNG** | 窗口图标、安装程序图标 | `.png` 512x512 | 🔴 高 |
| **设置图标** | 设置窗口标题栏图标 | `.png` 32x32 | 🟡 中 |
| **聊天图标** | 聊天按钮图标（替换纯文字"聊天"） | `.png` 48x48 | 🟡 中 |
| **日记图标** | 偷看日记按钮图标 | `.png` 48x48 | 🟡 中 |
| **玩耍图标** | 玩耍按钮图标 | `.png` 48x48 | 🟢 低 |
| **关闭按钮图标** | ✕ 按钮美化（当前纯文字） | `.png` 24x24 | 🟢 低 |
| **托盘图标-在线** | 系统托盘：桌宠运行中 | `.ico` 或 `.png` 16x16 | 🟡 中 |
| **托盘图标-有新消息** | 系统托盘：有未读搭话 | `.ico` 或 `.png` 16x16 | 🟢 低 |
| **表情包集合** | 聊天中发送的快捷表情 | 每张 120x120 PNG，10-20 张 | 🟡 中 |
| **空闲变化 GIF** | 第 3 节提到的推眼镜/歪头等短 GIF | 见第 3 节素材表 | 🟡 中 |
| **语音消息波形动画** | 录音时/播放语音时的波形动效 | 可用代码绘制，也可用 GIF | 🟢 低 |
| **登录页背景** | 登录/注册窗口背景图 | `.png` 1920x1080 | 🟢 低 |
| **桌面宠物阴影** | 宠物底部投影（增加立体感） | `.png` 半透明椭圆阴影 | 🟢 低 |

### 图标制作建议

- **AI 生图生成角色相关图标**：用角色正面图 + 提示词生成不同用途的图标
- **应用图标**最重要：用角色 Q 版头像裁剪为圆形 + 主题色底色 → 导出多尺寸 ico
- **按钮图标**可以用 emoji 替代或纯 CSS/QSS 绘制，不必强求图片图标

### 预估工作量

| 项目 | 工作量 |
|------|--------|
| 应用图标设计 + 导出多尺寸 | 1-2h |
| 按钮图标（聊天/日记/设置/玩耍） | 2-3h |
| 表情包 10-20 张 | 3-5h（AI 生图 + 后期处理） |
| 托盘图标 | 0.5h |
| **合计** | **6.5-10.5h** |

---

## 6. 总工作量估算

| 模块 | 最低工时 | 最高工时 | 优先级 |
|------|----------|----------|--------|
| 窥屏升级 L2+L3 | 5h | 6h | 🔴 高 |
| 搭话功能（规则模板版） | 6h | 9h | 🔴 高 |
| 待机动画与表情 | 9.5h | 15.5h | 🟡 中 |
| 聊天气泡优化 | 11h | 17h | 🟡 中 |
| 图标与缺失素材 | 6.5h | 10.5h | 🟢 中低 |
| **合计** | **38h** | **58h** | |

---

## 建议实施顺序

考虑到"可视化效果修改起来很费时间和精力"，建议分批推进：

### 第一批：低成本高收益（约 12h）
1. **窥屏 L2+L3**（5-6h）→ AI 日记质量立竿见影
2. **搭话功能基础版**（6h）→ 宠物变得"主动"，可玩性大增

### 第二批：UI 表现提升（约 20h）
3. **待机动画系统**（10h）→ 宠物"活"起来
4. **聊天气泡基础优化**（10h）→ 聊天体验接近主流 IM

### 第三批：精细打磨（约 20h）
5. **图标与表情包**（10h）→ 整体质感提升
6. **窥屏 L4 OCR**（8h）→ AI 日记的终极形态
7. **搭话 LLM 版**（4h）→ 搭话更有"灵魂"

---

## 附录：后端安全性校验提醒

> ⚠️ 你提到后端安全性校验还没改。建议在做上述 UI 升级前，先花 1-2 小时把 Token 校验、请求签名、SQL 注入防护等基础安全措施加上。UI 做得再好，后端裸奔也是隐患。

需要在 `net_connect.py` 的 Flask 路由中检查：
- [ ] 用户身份 Token 校验（JWT / Session）
- [ ] API Key 不在前端泄露
- [ ] SQL 注入防护（当前使用的 SQLAlchemy ORM 参数化查询已经基本安全，但需确认无原生 SQL 拼接）
- [ ] 请求频率限制（防止刷接口）
- [ ] CORS 限制（如果前后端分离部署）
