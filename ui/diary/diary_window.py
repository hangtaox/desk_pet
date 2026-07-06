"""
日记容器窗口
- 无边框 + 置顶 + 透明背景
- 全窗口区域可拖拽移动
- 正确的 closeEvent 子类化（而非 monkey-patch）
"""
from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtWidgets import QWidget


class DiaryWindow(QWidget):
    """
    日记容器窗口
    - 无边框 + 置顶 + 透明背景
    - 自带拖拽移动（全窗口区域可拖）
    - 正确的 closeEvent 子类化
    """

    window_closed = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("日记")
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setStyleSheet("background: transparent;")
        self.resize(800, 600)
        self.setMinimumSize(400, 300)

        # ── 拖拽状态 ──
        self._drag_pos = None
        self._drag_win_pos = None

    def closeEvent(self, event):
        """关闭窗口时通知外部"""
        self.window_closed.emit()
        event.accept()

    def mousePressEvent(self, event):
        """全窗口区域按下即可拖拽"""
        if event.button() == Qt.LeftButton:
            self._drag_pos = event.globalPos()
            self._drag_win_pos = self.pos()

    def mouseMoveEvent(self, event):
        """拖拽移动"""
        if self._drag_pos is not None and event.buttons() == Qt.LeftButton:
            delta = event.globalPos() - self._drag_pos
            self.move(self._drag_win_pos + delta)

    def mouseReleaseEvent(self, event):
        """结束拖拽"""
        self._drag_pos = None
        self._drag_win_pos = None
