"""
日记动画播放器 v2
合并 open_animation.py 和 page_turn_animation.py，统一视频播放组件
- 支持指定视频路径播放
- 支持循环播放模式（生成等待期间）
- 可作为 QWidget 嵌入容器，与其他组件无缝切换，避免独立窗口的掉帧问题
"""
from PyQt5.QtWidgets import QWidget, QVBoxLayout, QLabel
from PyQt5.QtCore import Qt, QTimer, pyqtSignal
from PyQt5.QtGui import QImage, QPixmap
import cv2
from utils.logger import logger


# ── 视频路径常量（集中管理） ──────────────────────────
ANIMATION_FLIP    = r"D:\wechat-ai\desk_pet\assets\diary\翻页.mp4"        # 翻页过程动画
ANIMATION_BLANK   = r"D:\wechat-ai\desk_pet\assets\diary\翻到空白页.mp4"  # 翻到空白页动画


class DiaryAnimationPlayer(QWidget):
    """
    日记动画播放器

    用法:
        player = DiaryAnimationPlayer()
        player.animation_finished.connect(on_done)
        player.play(ANIMATION_FLIP)       # 单次播放
        player.play(ANIMATION_BLANK, loop=True)  # 循环播放
        player.stop()                     # 停止并清空画面

    信号:
        animation_finished : 单次播放完成（非循环模式下）
        loop_cycle_done    : 循环模式下每一轮播放完成
    """

    animation_finished = pyqtSignal()
    loop_cycle_done    = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setStyleSheet("background: transparent;")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        self.video_label = QLabel()
        self.video_label.setAlignment(Qt.AlignCenter)
        self.video_label.setStyleSheet("background: transparent;")
        # 鼠标事件穿透 → 动画播放器的拖拽逻辑接管拖拽
        self.video_label.setAttribute(Qt.WA_TransparentForMouseEvents)
        layout.addWidget(self.video_label)

        self.cap = None
        self.timer = QTimer()
        self.timer.timeout.connect(self._update_frame)

        self._loop = False
        self._video_path = ""

        # ── 拖拽支持（动画播放期间也能移动窗口） ──
        self._drag_pos = None
        self._drag_win_pos = None

    # ═══════════════════════════════════════════════════════════
    # 公共接口
    # ═══════════════════════════════════════════════════════════

    def play(self, video_path: str, loop: bool = False):
        """
        播放指定视频

        Args:
            video_path: 视频文件路径
            loop: True=循环播放（每轮结束发 loop_cycle_done），False=播完发 animation_finished
        """
        self.stop()  # 先停止当前播放
        self._loop = loop
        self._video_path = video_path

        self.cap = cv2.VideoCapture(video_path)
        if not self.cap.isOpened():
            logger.error(f"[DiaryAnimation] 无法打开视频: {video_path}")
            if loop:
                self.loop_cycle_done.emit()
            else:
                self.animation_finished.emit()
            return

        fps = self.cap.get(cv2.CAP_PROP_FPS)
        if fps <= 0:
            fps = 30

        self.timer.start(int(1000 / fps))

    def stop(self):
        """停止播放，清空画面"""
        self._loop = False
        self.timer.stop()
        if self.cap:
            self.cap.release()
            self.cap = None
        self.video_label.clear()

    # ═══════════════════════════════════════════════════════════
    # 内部
    # ═══════════════════════════════════════════════════════════

    def _update_frame(self):
        if self.cap is None:
            return

        ret, frame = self.cap.read()

        if not ret:
            if self._loop:
                # 循环模式：自动重新打开视频继续播，不中断
                # 仅发信号通知控制器检查生成状态，循环自维持
                self.cap.release()
                self.cap = cv2.VideoCapture(self._video_path)
                self.loop_cycle_done.emit()
                return
            else:
                # 非循环模式：停止并通知完成
                self.timer.stop()
                if self.cap:
                    self.cap.release()
                    self.cap = None
                self.animation_finished.emit()
                return

        # BGR → RGB
        frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        # 缩放适配控件大小
        frame = cv2.resize(frame, (self.width(), self.height()))
        # 转为 QPixmap 显示
        h, w, ch = frame.shape
        bytes_per_line = ch * w
        qt_image = QImage(frame.data, w, h, bytes_per_line, QImage.Format_RGB888)
        self.video_label.setPixmap(QPixmap.fromImage(qt_image))

    # ═══════════════════════════════════════════════════════════
    # 拖拽支持（动画播放期间也能拖动窗口）
    # video_label 已设置 WA_TransparentForMouseEvents，鼠标事件到达此处
    # ═══════════════════════════════════════════════════════════

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._drag_pos = event.globalPos()
            self._drag_win_pos = self.window().pos()

    def mouseMoveEvent(self, event):
        if self._drag_pos is not None and event.buttons() == Qt.LeftButton:
            delta = event.globalPos() - self._drag_pos
            self.window().move(self._drag_win_pos + delta)

    def mouseReleaseEvent(self, event):
        self._drag_pos = None
        self._drag_win_pos = None
