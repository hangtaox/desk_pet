"""
语音输入控件 — 按住说话按钮

只有一个模式：按住说话（hold）。松开后触发 recording_finished 信号。
"""

from PyQt5.QtWidgets import QPushButton
from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtGui import QFont


class HoldSpeakButton(QPushButton):
    """
    按住说话按钮 — 按下开始录音，松开停止。

    信号：
      recording_started()  — 开始录音
      recording_finished() — 录音结束
    """

    recording_started = pyqtSignal()
    recording_finished = pyqtSignal()

    IDLE_TEXT = "🎤 按住说话"
    RECORDING_TEXT = "🔴 录音中…松手发送"

    def __init__(self, label: str = None, parent=None):
        super().__init__(parent)
        self._label = label or self.IDLE_TEXT
        self._is_recording = False
        self._update_style()

        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumHeight(50)
        self.setFont(QFont("Microsoft YaHei", 14))

        self.pressed.connect(self._on_press)
        self.released.connect(self._on_release)

    @property
    def is_recording(self) -> bool:
        return self._is_recording

    def _on_press(self):
        if not self._is_recording:
            self._is_recording = True
            self._update_style()
            self.recording_started.emit()

    def _on_release(self):
        if self._is_recording:
            self._is_recording = False
            self._update_style()
            self.recording_finished.emit()

    def _update_style(self):
        if self._is_recording:
            self.setText(self.RECORDING_TEXT)
            self.setStyleSheet("""
                QPushButton {
                    background-color: #ff4444; color: white;
                    border: none; border-radius: 25px;
                    font-size: 16px; font-weight: bold;
                }
                QPushButton:hover { background-color: #ff6666; }
            """)
        else:
            self.setText(self._label)
            self.setStyleSheet("""
                QPushButton {
                    background-color: #4CAF50; color: white;
                    border: none; border-radius: 25px;
                    font-size: 16px; font-weight: bold;
                }
                QPushButton:hover { background-color: #66BB6A; }
            """)
