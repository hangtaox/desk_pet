import sys
from PyQt5.QtWidgets import (QApplication, QWidget, QLabel, QLineEdit,
                             QPushButton, QVBoxLayout, QHBoxLayout, QMessageBox)
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QFont, QIcon
from PyQt5.QtGui import QMovie, QPainter, QTransform

class MirrorableLabel(QLabel):
    """支持水平镜像显示的 QLabel，用于左/右行走方向"""
    def __init__(self, parent=None):
        super().__init__(parent)
        self._mirrored = False

    def setMirrored(self, mirrored: bool):
        if self._mirrored != mirrored:
            self._mirrored = mirrored
            self.update()

    def paintEvent(self, event):
        if self._mirrored and self.movie():
            painter = QPainter(self)
            pixmap = self.movie().currentPixmap()
            if not pixmap.isNull():
                mirrored_pixmap = pixmap.transformed(QTransform().scale(-1, 1))
                x = (self.width() - mirrored_pixmap.width()) // 2
                y = (self.height() - mirrored_pixmap.height()) // 2
                painter.drawPixmap(x, y, mirrored_pixmap)
        else:
            super().paintEvent(event)


class DeskPetWindow(QWidget):
    ASSETS = {
        "start_anim": r"D:\wechat-ai\desk_pet\assets\gif\idle\idle.gif",
        "firework_anim": r"D:\wechat-ai\desk_pet\assets\gif\fireworks\2\firework2.gif",
        "turn_around_anim": r"D:\wechat-ai\desk_pet\assets\gif\turn_around.gif",
        "walk_anim" : r"D:\wechat-ai\desk_pet\assets\gif\walk\walk.gif",
    }

    def __init__(self):
        super().__init__()
        self.init_ui()

        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_TranslucentBackground)

        # 用于拖动功能的变量
        self.dragging = False
        self.drag_position = None
        self.current_anim = None
        self._last_drag_x = None  # 记录上一次拖动的 X 坐标，用于判断方向



    def init_ui(self):
        self.setStyleSheet("""
        
        """)
        self.character_gif = MirrorableLabel()

        self.character_gif.setAlignment(Qt.AlignCenter)
        self.movie = QMovie(self.ASSETS["start_anim"])
        self.current_anim = "start_anim"
        self.character_gif.setMovie(self.movie)
        self.movie.start()

        self.main_layout = QVBoxLayout()

        self.main_layout.addWidget(self.character_gif)
        self.button_layout = QHBoxLayout()
        self.chat_button = QPushButton("聊天")
        self.play_button = QPushButton("玩耍")
        self.look_button = QPushButton("偷看日记")
        self.setting_button = QPushButton("设置")
        self.exit_button = QPushButton("✕")  # 退出按钮
        self.exit_button.setFixedSize(30, 30)  # 设置固定大小
        self.exit_button.setStyleSheet("""
            QPushButton {
                background-color: #ff5e5b;
                color: white;
                border: none;
                border-radius: 15px;
                font-weight: bold;
                font-size: 14px;
            }
            QPushButton:hover {
                background-color: #ff4444;
            }
        """)
        self.exit_button.clicked.connect(self.close)  # 连接关闭事件
        
        self.button_layout.addStretch()
        self.button_layout.addWidget(self.chat_button)
        self.button_layout.addWidget(self.play_button)
        self.button_layout.addWidget(self.look_button)
        self.button_layout.addWidget(self.setting_button)
        self.button_layout.addWidget(self.exit_button)  # 添加退出按钮
        self.button_layout.addStretch()
        self.main_layout.addLayout(self.button_layout)

        self.setLayout(self.main_layout)

    # ========== 鼠标拖动事件 ==========
    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.dragging = True
            self.drag_position = event.globalPos() - self.frameGeometry().topLeft()
            self._last_drag_x = event.globalPos().x()
            event.accept()

    def mouseMoveEvent(self, event):
        if self.dragging and event.buttons() == Qt.LeftButton:
            current_x = event.globalPos().x()
            if self._last_drag_x is not None:
                if current_x < self._last_drag_x:
                    self.character_gif.setMirrored(True)   # 向左拖 → 镜像播放
                elif current_x > self._last_drag_x:
                    self.character_gif.setMirrored(False)  # 向右拖 → 正常播放
            self._last_drag_x = current_x

            self.move(event.globalPos() - self.drag_position)
            if self.current_anim != "walk_anim":
                self.movie.stop()
                self.movie = QMovie(self.ASSETS["walk_anim"])
                self.character_gif.setMovie(self.movie)
                self.movie.start()
                self.current_anim = "walk_anim"
            event.accept()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.movie.stop()
            self.movie = QMovie(self.ASSETS["start_anim"])
            self.character_gif.setMovie(self.movie)
            self.movie.start()
            self.current_anim = "start_anim"
            self.character_gif.setMirrored(False)  # 松开时恢复正常方向
            self.dragging = False
            self._last_drag_x = None
            event.accept()

if __name__ == '__main__':
    app = QApplication(sys.argv)
    window = DeskPetWindow()
    window.show()
    sys.exit(app.exec_())