"""
桌宠自动搭话气泡组件

两种模式：
  - TextBubble:   纯文字气泡（打招呼、提醒休息等）
  - StickerBubble: 表情包 + 可选音频播放

特性：淡入动画 → 停留 N 秒 → 淡出消失，出现在桌宠附近
"""

import os
from PyQt5.QtWidgets import (
    QWidget, QLabel, QVBoxLayout, QHBoxLayout, QPushButton,
    QGraphicsOpacityEffect, QFrame,
)
from utils.logger import logger
from PyQt5.QtCore import (
    Qt, QPropertyAnimation, QEasingCurve, QTimer,
    QParallelAnimationGroup, QSequentialAnimationGroup,
    pyqtSignal, QPoint, QRect,
)
from PyQt5.QtGui import QFont, QPixmap, QColor, QPainter, QPainterPath, QPen, QBrush


# ═══════════════════════════════════════════════════════════════
# 颜色主题
# ═══════════════════════════════════════════════════════════════

THEME = {
    "bg": "#FFF8E7",          # 暖米色背景
    "border": "#FFB74D",      # 橙色边框
    "text": "#5D4037",        # 深棕色文字
    "shadow": QColor(0, 0, 0, 40),
    "accent": "#FF8A65",      # 点缀色
    "sticker_bg": "#FFFFFF",  # 表情包区背景
}


# ═══════════════════════════════════════════════════════════════
# 气泡基类
# ═══════════════════════════════════════════════════════════════

class _BubbleBase(QWidget):
    """气泡基类：圆角、阴影、淡入淡出、自动消失"""

    dismissed = pyqtSignal()

    def __init__(self, parent=None, duration_ms: int = 4000):
        super().__init__(parent)
        self._duration_ms = duration_ms
        self._opacity_effect = QGraphicsOpacityEffect(self)
        self._opacity_effect.setOpacity(0.0)
        self.setGraphicsEffect(self._opacity_effect)

        self.setWindowFlags(Qt.ToolTip | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)

    # ── 动画 ──

    def _animate_in(self):
        """淡入 + 轻微上移"""
        geo = self.geometry()

        # 透明度动画
        self._fade_in = QPropertyAnimation(self._opacity_effect, b"opacity")
        self._fade_in.setDuration(300)
        self._fade_in.setStartValue(0.0)
        self._fade_in.setEndValue(1.0)
        self._fade_in.setEasingCurve(QEasingCurve.OutCubic)

        # 位置动画（从下方 10px 上移）
        start_geo = QRect(geo.x(), geo.y() + 10, geo.width(), geo.height())
        self._slide = QPropertyAnimation(self, b"geometry")
        self._slide.setDuration(300)
        self._slide.setStartValue(start_geo)
        self._slide.setEndValue(geo)
        self._slide.setEasingCurve(QEasingCurve.OutCubic)

        self._group_in = QParallelAnimationGroup()
        self._group_in.addAnimation(self._fade_in)
        self._group_in.addAnimation(self._slide)
        self._group_in.start()

    def _animate_out(self):
        """淡出 → 关闭"""
        self._fade_out = QPropertyAnimation(self._opacity_effect, b"opacity")
        self._fade_out.setDuration(250)
        self._fade_out.setStartValue(1.0)
        self._fade_out.setEndValue(0.0)
        self._fade_out.setEasingCurve(QEasingCurve.InCubic)
        self._fade_out.finished.connect(self._on_dismissed)
        self._fade_out.start()

    def _start_timer(self):
        """到时间自动消失"""
        QTimer.singleShot(self._duration_ms, self._animate_out)

    def _on_dismissed(self):
        self.close()
        self.dismissed.emit()

    # ── 绘制 ──

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        # 阴影
        shadow_rect = QRect(2, 2, self.width() - 4, self.height() - 4)
        shadow_path = QPainterPath()
        shadow_path.addRoundedRect(shadow_rect, 16, 16)
        painter.fillPath(shadow_path, QBrush(THEME["shadow"]))

        # 背景
        bg_rect = QRect(0, 0, self.width() - 4, self.height() - 4)
        bg_path = QPainterPath()
        bg_path.addRoundedRect(bg_rect, 15, 15)
        painter.fillPath(bg_path, QBrush(QColor(THEME["bg"])))

        # 边框
        pen = QPen(QColor(THEME["border"]), 2)
        painter.setPen(pen)
        painter.drawPath(bg_path)

        # 小三角（指向宠物）
        self._draw_triangle(painter)

    def _draw_triangle(self, painter: QPainter):
        """底部小三角"""
        cx = self.width() // 2
        tri_w, tri_h = 12, 8
        y_base = self.height() - 5

        path = QPainterPath()
        path.moveTo(cx - tri_w // 2, y_base)
        path.lineTo(cx + tri_w // 2, y_base)
        path.lineTo(cx, y_base + tri_h)
        path.closeSubpath()

        painter.fillPath(path, QBrush(QColor(THEME["bg"])))

        # 三角边框（左、右两条线）
        pen = QPen(QColor(THEME["border"]), 2)
        painter.setPen(pen)
        painter.drawLine(cx - tri_w // 2, y_base, cx, y_base + tri_h)
        painter.drawLine(cx + tri_w // 2, y_base, cx, y_base + tri_h)


# ═══════════════════════════════════════════════════════════════
# 文字气泡
# ═══════════════════════════════════════════════════════════════

class TextBubble(_BubbleBase):
    """
    纯文字自动搭话气泡

    用法:
        bubble = TextBubble("该休息一下啦~  ♨", duration_ms=3500)
        bubble.show_near(pet_window)
    """

    def __init__(self, text: str, duration_ms: int = 4000):
        super().__init__(duration_ms=duration_ms)
        self._setup_ui(text)

    def _setup_ui(self, text: str):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 14, 18, 18)

        self.label = QLabel(text)
        self.label.setWordWrap(True)
        self.label.setFont(QFont("Microsoft YaHei", 13))
        self.label.setStyleSheet(f"color: {THEME['text']}; background: transparent;")
        self.label.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.label)

        self.adjustSize()
        # 限制最大宽度
        if self.width() > 320:
            self.setFixedWidth(320)
            self.label.setFixedWidth(284)
            self.adjustSize()

    def show_near(self, target: QWidget):
        """显示在目标窗口上方"""
        self._position_near(target, offset_y=-self.height() - 12)
        self.show()
        self._animate_in()
        self._start_timer()

    def _position_near(self, target: QWidget, offset_y: int = 0):
        """将气泡定位到目标窗口的顶部居中位置"""
        target_geo = target.geometry()
        target_global = target.mapToGlobal(QPoint(0, 0))
        target_geo.moveTopLeft(target_global)

        bx = target_geo.center().x() - self.width() // 2
        by = target_geo.top() + offset_y
        self.move(bx, by)


# ═══════════════════════════════════════════════════════════════
# 表情包 + 音频气泡
# ═══════════════════════════════════════════════════════════════

class StickerBubble(_BubbleBase):
    """
    表情包 + 可选音频的自动搭话气泡

    用法:
        bubble = StickerBubble(
            sticker_path="./assets/sticker/wave.png",
            audio_path="./assets/audio/greeting.wav",
            subtitle="哟！你来啦~",
            duration_ms=5000,
        )
        bubble.show_near(pet_window)
    """

    def __init__(
        self,
        sticker_path: str = None,
        audio_path: str = None,
        subtitle: str = "",
        duration_ms: int = 5000,
    ):
        super().__init__(duration_ms=duration_ms)
        self._audio_path = audio_path
        self._setup_ui(sticker_path, subtitle)

    def _setup_ui(self, sticker_path: str | None, subtitle: str):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(14, 14, 14, 14)
        main_layout.setSpacing(8)

        # ── 表情包区域 ──
        self.sticker_label = QLabel()
        self.sticker_label.setAlignment(Qt.AlignCenter)
        self.sticker_label.setFixedSize(120, 120)
        self.sticker_label.setStyleSheet(
            f"background: {THEME['sticker_bg']};"
            "border-radius: 12px;"
            f"border: 1px solid {THEME['border']};"
        )

        if sticker_path and os.path.exists(sticker_path):
            pix = QPixmap(sticker_path).scaled(
                110, 110, Qt.KeepAspectRatio, Qt.SmoothTransformation
            )
            self.sticker_label.setPixmap(pix)
        else:
            # 占位：显示 emoji
            self.sticker_label.setText("🐱")
            self.sticker_label.setFont(QFont("Segoe UI Emoji", 40))
            self.sticker_label.setStyleSheet(
                f"background: {THEME['sticker_bg']};"
                "border-radius: 12px;"
                f"border: 1px solid {THEME['border']};"
                "color: #333;"
            )

        main_layout.addWidget(self.sticker_label, alignment=Qt.AlignCenter)

        # ── 底部：字幕 + 播放按钮 ──
        bottom_row = QHBoxLayout()
        bottom_row.setContentsMargins(0, 0, 0, 0)
        bottom_row.setSpacing(8)

        if subtitle:
            self.sub_label = QLabel(subtitle)
            self.sub_label.setFont(QFont("Microsoft YaHei", 12))
            self.sub_label.setStyleSheet(f"color: {THEME['text']}; background: transparent;")
            bottom_row.addWidget(self.sub_label)

        bottom_row.addStretch()

        # 音频播放按钮（仅当有音频时显示）
        if audio_path and os.path.exists(audio_path):
            self.play_btn = QPushButton("🔊")
            self.play_btn.setFixedSize(32, 32)
            self.play_btn.setCursor(Qt.PointingHandCursor)
            self.play_btn.setStyleSheet(f"""
                QPushButton {{
                    background: {THEME['accent']};
                    color: white;
                    border: none;
                    border-radius: 16px;
                    font-size: 14px;
                }}
                QPushButton:hover {{
                    background: #ff6e40;
                }}
            """)
            self.play_btn.clicked.connect(self._play_audio)
            bottom_row.addWidget(self.play_btn)

        main_layout.addLayout(bottom_row)

        self.adjustSize()
        self.setFixedWidth(max(self.width(), 160))

    def _play_audio(self):
        """播放音频（需要在主窗口中集成播放器）"""
        if not self._audio_path:
            return
        # 发射信号让外部处理播放，这里用简单的 QSound 做 fallback
        try:
            from PyQt5.QtMultimedia import QSound
            QSound.play(self._audio_path)
        except Exception:
            logger.warning(f"[StickerBubble] 无法播放音频: {self._audio_path}")

    def show_near(self, target: QWidget):
        """显示在目标窗口上方"""
        self._position_near(target, offset_y=-self.height() - 12)
        self.show()
        self._animate_in()
        self._start_timer()

    def _position_near(self, target: QWidget, offset_y: int = 0):
        target_geo = target.geometry()
        target_global = target.mapToGlobal(QPoint(0, 0))
        target_geo.moveTopLeft(target_global)

        bx = target_geo.center().x() - self.width() // 2
        by = target_geo.top() + offset_y
        self.move(bx, by)


# ═══════════════════════════════════════════════════════════════
# 快捷 API
# ═══════════════════════════════════════════════════════════════

def say(text: str, target: QWidget, duration_ms: int = 4000):
    """快捷文字搭话"""
    bubble = TextBubble(text, duration_ms=duration_ms)
    bubble.show_near(target)
    return bubble


def show_sticker(
    target: QWidget,
    sticker_path: str = None,
    audio_path: str = None,
    subtitle: str = "",
    duration_ms: int = 5000,
):
    """快捷表情包搭话"""
    bubble = StickerBubble(
        sticker_path=sticker_path,
        audio_path=audio_path,
        subtitle=subtitle,
        duration_ms=duration_ms,
    )
    bubble.show_near(target)
    return bubble


# ═══════════════════════════════════════════════════════════════
# 自测入口
# ═══════════════════════════════════════════════════════════════

if __name__ == "__main__":
    import sys
    from PyQt5.QtWidgets import QApplication, QPushButton

    app = QApplication(sys.argv)

    # 模拟一个桌宠窗口
    pet = QWidget()
    pet.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
    pet.setAttribute(Qt.WA_TranslucentBackground)
    pet.setFixedSize(200, 300)
    pet.setStyleSheet("background: rgba(255,200,150,0.6); border-radius: 20px;")

    gif_label = QLabel("🐱")
    gif_label.setAlignment(Qt.AlignCenter)
    gif_label.setFont(QFont("Segoe UI Emoji", 80))

    btn_test1 = QPushButton("文字搭话")
    btn_test2 = QPushButton("表情包搭话")

    layout = QVBoxLayout(pet)
    layout.addWidget(gif_label)
    layout.addWidget(btn_test1)
    layout.addWidget(btn_test2)

    # 点击按钮触发气泡
    btn_test1.clicked.connect(
        lambda: say("该休息一下啦~\n起来走动走动吧 ♨", pet)
    )
    btn_test2.clicked.connect(
        lambda: show_sticker(pet, subtitle="哟！你来啦~", duration_ms=5000)
    )

    pet.show()
    pet.move(500, 300)
    sys.exit(app.exec_())
