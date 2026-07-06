import sys
import os
import uuid
from PyQt5.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout,
                             QHBoxLayout, QLabel, QTextEdit, QProgressBar,
                             QPushButton, QListWidget, QListWidgetItem, QFrame, QAbstractItemView,
                             QMenu, QAction, QMessageBox)
from PyQt5.QtCore import Qt, pyqtSignal, QSize, QUrl, QTimer
from PyQt5.QtGui import QIcon, QPixmap, QFont
from PyQt5.QtMultimedia import QMediaPlayer, QMediaContent

from ui.chat.voice_input import HoldSpeakButton
from utils.logger import logger

# ================== 基础样式表 ==================
BASE_STYLESHEET = """
/* 侧边栏基础样式 */
QListWidget#contactList { outline: none; }
QListWidget#contactList::item {
    height: 90px; padding: 15px; font-weight: bold;
    background-color: rgba(255, 255, 255, 0.45); 
    border-bottom: 1px solid rgba(255, 255, 255, 0.3); margin-bottom: 2px;
}
QListWidget#contactList::item:hover { background-color: rgba(255, 255, 255, 0.6); }

/* 容器与输入区 */
QWidget#rightWidget { background-color: rgba(255, 255, 255, 0.9); }
QLabel#headerLabel {
    font-family: "Microsoft YaHei"; font-size: 22px; font-weight: bold;
    padding: 15px; background-color: rgba(255, 255, 255, 0.5);
}
QListWidget#messageList { background-color: transparent; border: none; }
QFrame#inputContainer { background-color: rgba(255, 255, 255, 0.95); }

/* 工具栏与输入 */
QPushButton#toolBtn {
    background-color: transparent; border: none; border-radius: 8px;
    padding: 5px; font-size: 24px;
}
QPushButton#toolBtn:hover { background-color: #ffe0b2; }
QTextEdit#inputText {
    border: none; background-color: transparent; font-size: 20px;
    color: #333; padding: 15px;
}
QPushButton#sendBtn {
    color: white; border: none; border-radius: 15px;
    padding: 12px 35px; font-weight: bold; font-size: 18px;
}
"""

# ================== 自定义语音气泡组件 ==================
class VoiceBubble(QFrame):
    """
    语音消息气泡 — 现代音频播放器风格
    布局：[▶ 按钮] [▂▄▆█ 波形条] [⏱ 时长]
    """

    WAVE_BAR_COUNT = 18
    WAVE_MIN_H = 3
    WAVE_MAX_H = 18

    def __init__(self, audio_path, duration_sec, theme_color, parent_window):
        super().__init__()
        self.audio_path = audio_path
        self.parent_window = parent_window
        self.theme_color = theme_color
        self._progress_ratio = 0.0
        self._wave_bars: list[QWidget] = []
        self._wave_heights = self._gen_wave_heights()

        # ── 布局 ──
        self.layout = QHBoxLayout(self)
        self.layout.setContentsMargins(10, 6, 12, 6)
        self.layout.setSpacing(10)

        # 1. 播放按钮 — 圆形渐变小按钮
        self.play_btn = QPushButton()
        self.play_btn.setFixedSize(34, 34)
        self.play_btn.setCursor(Qt.PointingHandCursor)
        self.play_btn.clicked.connect(self.on_click)

        # 2. 波形可视化（替代传统进度条）
        self.wave_container = QWidget()
        self.wave_layout = QHBoxLayout(self.wave_container)
        self.wave_layout.setContentsMargins(0, 0, 0, 0)
        self.wave_layout.setSpacing(2)
        self.wave_layout.setAlignment(Qt.AlignVCenter)

        for h in self._wave_heights:
            bar = QWidget()
            bar.setFixedSize(3, h)
            bar.setStyleSheet("background: #dbd0c7; border-radius: 2px;")
            self.wave_layout.addWidget(bar)
            self._wave_bars.append(bar)

        # 3. 时长标签
        mins, secs = divmod(duration_sec, 60)
        self.time_label = QLabel(f"{mins}:{secs:02d}")
        self.time_label.setMinimumWidth(34)
        self.time_label.setAlignment(Qt.AlignRight | Qt.AlignVCenter)

        # ── 组装 ──
        self.layout.addWidget(self.play_btn)
        self.layout.addWidget(self.wave_container, stretch=1)
        self.layout.addWidget(self.time_label)

        self.setFixedHeight(48)
        self.setMinimumWidth(180)
        self.set_style(is_playing=False)

    @staticmethod
    def _gen_wave_heights() -> list[int]:
        """生成自然的随机波形高度"""
        import random
        r = random.Random(42)
        return [
            r.randint(VoiceBubble.WAVE_MIN_H, VoiceBubble.WAVE_MAX_H)
            for _ in range(VoiceBubble.WAVE_BAR_COUNT)
        ]

    # ── 样式 ──

    def set_style(self, is_playing: bool):
        """播放/暂停切换样式"""
        c = self.theme_color
        t = "#4e342e"

        icon = "⏸" if is_playing else "▶"
        self.play_btn.setText(icon)
        self.play_btn.setStyleSheet(f"""
            QPushButton {{
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                    stop:0 {c}, stop:1 #ff9966);
                color: white;
                border: none;
                border-radius: 17px;
                font-size: 14px;
            }}
            QPushButton:hover {{
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                    stop:0 #ff8a65, stop:1 #ff7043);
            }}
        """)

        self.setStyleSheet(f"""
            VoiceBubble {{
                background: #fffefb;
                border: 1.5px solid {c};
                border-radius: 24px;
            }}
        """)

        self.time_label.setStyleSheet(
            f"color: {t}; font-size: 13px; font-weight: 500; background: transparent;"
        )

        self._repaint_wave()

    def _repaint_wave(self):
        """已播放 → 渐变主色，未播放 → 浅灰"""
        done_count = int(self._progress_ratio * self.WAVE_BAR_COUNT)
        for i, bar in enumerate(self._wave_bars):
            if i < done_count:
                bar.setStyleSheet(
                    f"background: qlineargradient(x1:0, y1:1, x2:0, y2:0,"
                    f"stop:0 {self.theme_color}, stop:1 #ff9966);"
                    "border-radius: 2px;"
                )
            else:
                bar.setStyleSheet("background: #dbd0c7; border-radius: 2px;")

    # ── 事件 ──

    def on_click(self):
        self.parent_window.handle_voice_click(self)

    def update_progress(self, current_ms: int, total_ms: int):
        """更新波形进度"""
        if total_ms > 0:
            self._progress_ratio = min(current_ms / total_ms, 1.0)
            self._repaint_wave()

    def reset_state(self):
        self._progress_ratio = 0.0
        self.set_style(is_playing=False)
        self._repaint_wave()


# ================== 主窗口类 ==================
class ChatWindow(QMainWindow):
    user_sent_signal = pyqtSignal(str, str, str) 
    delete_session_signal = pyqtSignal(int)               
    delete_message_signal = pyqtSignal(int, QListWidgetItem)
    close_to_deskpet_signal = pyqtSignal()  # 关闭窗口返回桌宠主界面信号

    def __init__(self):
        super().__init__()
        self.setWindowTitle("AI角色扮演")
        self.resize(1200, 800)
        self.SIDEBAR_RATIO = 0.375 
        
        self.current_theme = {} 
        self.current_mode = "Text"
        
        # --- 音频播放核心 ---
        self.player = QMediaPlayer()
        self.current_bubble = None # 记录当前正在播放哪个气泡
        
        # 绑定播放器信号
        self.player.positionChanged.connect(self.on_player_position_changed)
        self.player.stateChanged.connect(self.on_player_state_changed)
        self.player.mediaStatusChanged.connect(self.on_player_status_changed)

        self._init_ui()
        self._setup_context_menus() # [新增] 初始化右键菜单
    
    def _setup_context_menus(self):
        """[新增] 设置列表的右键菜单策略"""
        # 联系人列表右键
        self.contact_list.setContextMenuPolicy(Qt.CustomContextMenu)
        self.contact_list.customContextMenuRequested.connect(self.show_contact_menu)
        
        # 消息气泡列表右键
        self.message_list.setContextMenuPolicy(Qt.CustomContextMenu)
        self.message_list.customContextMenuRequested.connect(self.show_message_menu)

    def show_contact_menu(self, pos):
        """[新增] 联系人右键菜单"""
        item = self.contact_list.itemAt(pos)
        if not item: return
        
        menu = QMenu(self)
        delete_action = QAction("🗑️ 删除该角色所有对话记忆", self)
        delete_action.triggered.connect(lambda: self._confirm_delete_session(item))
        menu.addAction(delete_action)
        menu.exec_(self.contact_list.mapToGlobal(pos))

    def _confirm_delete_session(self, item):
        """[新增] 删除会话的二次确认弹窗"""
        reply = QMessageBox.question(self, '清空记忆', '确定要删除与该角色的所有聊天记录吗？此操作不可恢复！',
                                     QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if reply == QMessageBox.Yes:
            row = self.contact_list.row(item)
            self.delete_session_signal.emit(row)

    def show_message_menu(self, pos):
        """[新增] 消息气泡右键菜单"""
        item = self.message_list.itemAt(pos)
        if not item: return
        
        # 提取气泡绑定的数据库 ID
        msg_id = item.data(Qt.UserRole)
        if msg_id:
            menu = QMenu(self)
            del_action = QAction("❌ 删除此条消息", self)
            del_action.triggered.connect(lambda: self.delete_message_signal.emit(msg_id, item))
            menu.addAction(del_action)
            menu.exec_(self.message_list.mapToGlobal(pos))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        new_width = int(self.height() * self.SIDEBAR_RATIO)
        self.contact_list.setFixedWidth(new_width)

    def apply_theme(self, config):
        """应用主题配置"""
        self.current_theme = config 
        self.header_label.setText(f"✨ {config.get('name', 'AI助手')} ✨")

        # 提取颜色配置用于 QSS
        bg_img = config.get('bg_image', '')
        side_bg = config.get('sidebar_bg', '')
        p_color = config.get('primary_color', '#FF5E5B')
        a_color = config.get('accent_color', '#FFC857')
        t_color = config.get('text_color', '#4e342e')
        sel_bg  = config.get('select_bg', 'rgba(255, 235, 235, 0.9)')
        grad_start = config.get('send_btn_start', '#ff9966')
        grad_end   = config.get('send_btn_end', '#ff5e62')

        dynamic_qss = BASE_STYLESHEET + f"""
        QMainWindow {{ border-image: url('{bg_img}') 0 0 0 0 stretch stretch; }}
        QListWidget#contactList {{
            border-image: url('{side_bg}') 0 0 0 0 stretch stretch;
            border-right: 2px solid {a_color}; 
        }}
        QListWidget#contactList::item {{ color: {t_color}; }}
        QListWidget#contactList::item:selected,
        QListWidget#contactList::item:selected:!active {{
            background-color: {sel_bg}; color: {grad_end}; border-left: 6px solid {p_color};
        }}
        QLabel#headerLabel {{ color: {grad_end}; border-bottom: 2px solid {a_color}; }}
        QFrame#inputContainer {{ border-top: 1px solid {a_color}; }}
        QPushButton#toolBtn:checked {{
            background-color: {a_color}; color: {t_color}; border: 1px solid {p_color};
        }}
        QPushButton#sendBtn {{
            background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 {grad_start}, stop:1 {grad_end});
        }}
        QPushButton#sendBtn:hover {{
            background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 {grad_end}, stop:1 {grad_start});
        }}
        QPushButton#sendBtn:pressed {{ background-color: {p_color}; }}
        """
        self.setStyleSheet(dynamic_qss)

    def _create_normal_icon(self, image_path):
        pixmap = QPixmap(image_path)
        icon = QIcon()
        icon.addPixmap(pixmap, QIcon.Normal, QIcon.Off)
        icon.addPixmap(pixmap, QIcon.Selected, QIcon.Off) 
        icon.addPixmap(pixmap, QIcon.Selected, QIcon.On)
        return icon

    def _init_ui(self):
        main_widget = QWidget()
        self.setCentralWidget(main_widget)
        main_layout = QHBoxLayout(main_widget)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # 1. 左侧
        self.contact_list = QListWidget()
        self.contact_list.setObjectName("contactList")
        self.contact_list.setIconSize(QSize(70, 70))
        self.contact_list.setFocusPolicy(Qt.NoFocus)
        main_layout.addWidget(self.contact_list)

        # 2. 右侧
        right_widget = QWidget()
        right_widget.setObjectName("rightWidget")
        right_layout = QVBoxLayout(right_widget)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(0)

        self.header_label = QLabel("Loading...")
        self.header_label.setObjectName("headerLabel")
        self.header_label.setAlignment(Qt.AlignCenter)
        right_layout.addWidget(self.header_label)

        self.message_list = QListWidget()
        self.message_list.setObjectName("messageList")
        self.message_list.setSelectionMode(QAbstractItemView.NoSelection)
        self.message_list.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        right_layout.addWidget(self.message_list)

        # 底部输入区
        input_container = QFrame()
        input_container.setObjectName("inputContainer")
        input_layout = QVBoxLayout(input_container)
        input_layout.setContentsMargins(10, 2, 10, 5)
        input_layout.setSpacing(0) 

        toolbar_layout = QHBoxLayout()
        toolbar_layout.setContentsMargins(0, 0, 0, 0) 
        
        self.btn_text = self._create_tool_btn("📝", "文本对话", "Text")
        self.btn_voice = self._create_tool_btn("🎤", "语音交流", "Voice")
        self.btn_image = self._create_tool_btn("🖼️", "发送表情", "Image")
        self.btn_video = self._create_tool_btn("🎬", "视频通话", "Video")
        self.btn_text.setChecked(True)

        toolbar_layout.addWidget(self.btn_text)
        toolbar_layout.addWidget(self.btn_voice)
        toolbar_layout.addWidget(self.btn_image)
        toolbar_layout.addWidget(self.btn_video)
        toolbar_layout.addStretch()
        input_layout.addLayout(toolbar_layout)

        self.input_text = QTextEdit()
        self.input_text.setObjectName("inputText")
        self.input_text.setPlaceholderText("请输入内容... (Shift+Enter 换行)")
        self.input_text.setFixedHeight(100) 
        input_layout.addWidget(self.input_text)

        send_layout = QHBoxLayout()
        send_layout.setContentsMargins(0, 0, 0, 0) 
        send_layout.addStretch()
        self.send_btn = QPushButton("发送 (Send)")
        self.send_btn.setObjectName("sendBtn")
        self.send_btn.setCursor(Qt.PointingHandCursor)
        self.send_btn.clicked.connect(self.on_send_click)
        send_layout.addWidget(self.send_btn)
        
        input_layout.addLayout(send_layout)

        # ── 语音输入控件（默认隐藏，Voice 模式下显示）──
        self.btn_voice_to_text = HoldSpeakButton(label="🎤 按住说话转文字")
        self.btn_voice_to_text.setObjectName("voiceToTextBtn")
        self.btn_voice_to_text.hide()
        input_layout.addWidget(self.btn_voice_to_text)

        self.btn_voice_audio = HoldSpeakButton(label="📢 按住发送语音")
        self.btn_voice_audio.setObjectName("voiceAudioBtn")
        self.btn_voice_audio.hide()
        input_layout.addWidget(self.btn_voice_audio)
        right_layout.addWidget(input_container)
        main_layout.addWidget(right_widget)

    def _create_tool_btn(self, icon_text, tooltip, mode):
        btn = QPushButton(icon_text)
        btn.setToolTip(tooltip)
        btn.setProperty("mode", mode)
        btn.setObjectName("toolBtn")
        btn.setCheckable(True)
        btn.setFixedSize(55, 45)
        btn.clicked.connect(lambda: self.switch_mode(btn, mode))
        return btn

    def switch_mode(self, btn, mode):
        self.current_mode = mode
        for b in [self.btn_text, self.btn_voice, self.btn_image, self.btn_video]:
            b.setChecked(False)
        btn.setChecked(True)

        if mode == "Voice":
            # 保留输入框 + 显示两个按住说话按钮
            self.btn_voice_to_text.show()
            self.btn_voice_audio.show()
        else:
            self.btn_voice_to_text.hide()
            self.btn_voice_audio.hide()

    def on_send_click(self):
        text = self.input_text.toPlainText().strip()
        if not text:
            return
        self.input_text.clear()
        
        # [新增] 1. 生成一个独一无二的临时 ID
        temp_id = f"temp_{uuid.uuid4().hex}"
        
        # [新增] 2. 乐观更新：立刻在界面上画出气泡，毫无延迟！
        self.add_bubble(text, is_self=True, mode=self.current_mode, msg_id=temp_id)
        
        # [修改] 3. 把文本、模式和临时 ID 发给 Manager 去后台慢慢存
        self.user_sent_signal.emit(text, self.current_mode, temp_id)

    # ================== 播放控制逻辑 ==================
    def handle_voice_click(self, bubble_widget):
        """处理气泡点击事件"""
        
        # 情况1: 点击的是当前正在播放/暂停的气泡
        if self.current_bubble == bubble_widget:
            if self.player.state() == QMediaPlayer.PlayingState:
                self.player.pause()
            else:
                self.player.play()
            return

        # 情况2: 点击了一个新的气泡
        # 先重置上一个气泡的状态
        if self.current_bubble:
            self.current_bubble.reset_state()
        
        # 切换到新气泡
        self.current_bubble = bubble_widget
        
        if not os.path.exists(bubble_widget.audio_path):
            logger.warning("Audio file missing!")
            return

        content = QMediaContent(QUrl.fromLocalFile(bubble_widget.audio_path))
        self.player.setMedia(content)
        self.player.play()

    def on_player_state_changed(self, state):
        """监听播放器状态：更新图标"""
        if self.current_bubble:
            is_playing = (state == QMediaPlayer.PlayingState)
            self.current_bubble.set_style(is_playing)

    def on_player_position_changed(self, position):
        """监听播放进度：更新进度条"""
        if self.current_bubble:
            duration = self.player.duration()
            self.current_bubble.update_progress(position, duration)

    def on_player_status_changed(self, status):
        """监听媒体状态：播放结束时重置"""
        if status == QMediaPlayer.EndOfMedia:
            if self.current_bubble:
                self.current_bubble.reset_state()
                self.current_bubble = None # 播放结束，清除选中状态

    def add_bubble(self, content, is_self=True, mode="Text", audio_path=None, msg_id=None):
        widget = QWidget()
        layout = QHBoxLayout(widget)
        layout.setContentsMargins(25, 15, 25, 15) 
        layout.setSpacing(20)

        # 头像
        avatar = QLabel()
        avatar.setFixedSize(80, 80) 
        avatar.setScaledContents(True)
        
        if is_self:
            avatar.setPixmap(QPixmap("./assets/picture/avatar_user.png"))
            avatar.setStyleSheet("border-radius: 30px; border: 2px solid #fff;") 
        else:
            char_avatar = self.current_theme.get('avatar', './assets/picture/avatar_yoimiya.png')
            avatar.setPixmap(QPixmap(char_avatar))
            avatar.setStyleSheet("border-radius: 30px; border: 2px solid #fff;")

        # === 气泡内容 ===
        bubble_widget = None
        border_color = self.current_theme.get('accent_color', '#ffe0b2')
        
        if mode == "Voice" and not is_self and audio_path:
            # 1. 实例化自定义语音气泡
            # 这里的 5 是假时长，实际项目中你可以获取音频真实时长
            bubble_widget = VoiceBubble(audio_path, 5, border_color, self)
            bubble_widget.setFixedWidth(280) # 语音条固定宽度
            bubble_widget.setFixedHeight(60) # 语音条固定高度
            bubble_widget.setContextMenuPolicy(Qt.NoContextMenu)
        else:
            # 2. 普通文本气泡
            bubble_widget = QLabel(content)
            bubble_widget.setWordWrap(True)
            dynamic_max_width = int(self.width() * 0.75)
            bubble_widget.setMaximumWidth(dynamic_max_width)
            bubble_widget.setTextInteractionFlags(Qt.TextSelectableByMouse)
            
            bubble_widget.setContextMenuPolicy(Qt.NoContextMenu)
            common_style = """
                padding: 10px 15px; 
                border-radius: 12px;
                font-family: "Microsoft YaHei";
                font-size: 18px; 
                line-height: 1.4;
            """
            
            if is_self:
                bubble_widget.setStyleSheet(f"""
                    background-color: #dcf8c6; color: #000; border-top-right-radius: 4px;
                    {common_style}
                """)
            else:
                bubble_widget.setStyleSheet(f"""
                    background-color: #ffffff; color: #333;
                    border: 1px solid {border_color}; border-top-left-radius: 4px;
                    {common_style}
                """)

        # 布局方向
        if is_self:
            layout.addStretch()
            layout.addWidget(bubble_widget)
            layout.addWidget(avatar)
        else:
            layout.addWidget(avatar)
            layout.addWidget(bubble_widget)
            layout.addStretch()

        item = QListWidgetItem(self.message_list)
        item.setSizeHint(widget.sizeHint())
        # [新增] 将数据库的 msg_id 隐藏绑定在这个 UI 气泡上
        if msg_id is not None:
            item.setData(Qt.UserRole, msg_id)
        self.message_list.setItemWidget(item, widget)
        self.message_list.scrollToBottom()
    
    def update_bubble_id(self, temp_id, real_id):
        """[新增] 将气泡绑定的临时 ID 替换为数据库真实的 ID"""
        for i in range(self.message_list.count()):
            item = self.message_list.item(i)
            # 找到那个挂着临时牌子的气泡
            if item.data(Qt.UserRole) == temp_id:
                item.setData(Qt.UserRole, real_id) # 替换成真实的数据库 ID
                logger.info(f"[UI] 成功将气泡临时 ID {temp_id} 替换为真实 ID {real_id}")
                break

    def closeEvent(self, event):
        """重写关闭事件，返回桌宠主界面而不是退出程序"""
        event.ignore()  # 忽略关闭事件
        self.hide()  # 隐藏聊天窗口
        self.close_to_deskpet_signal.emit()  # 发送信号通知返回桌宠
if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = ChatWindow()
    
    # 1. 设置测试主题
    test_config = {
        "name": "长野原宵宫",
        "bg_image": "./assets/yoimiya_bg.png",
        "sidebar_bg": "./assets/sidebar_bg.png",
        "avatar": "./assets/avatar_yoimiya.png",
        "primary_color": "#FF5E5B",
        "accent_color": "#FFC857",
        "text_color": "#4e342e",
        "send_btn_start": "#ff9966",
        "send_btn_end": "#ff5e62"
    }
    window.apply_theme(test_config)
    
    # 2. [测试] 模拟音频
    # 确保根目录有 output_direct.wav，否则无法播放
    TEST_AUDIO_PATH = "./GPT_SoVITS/reference_audios/Chinese/emotions/yominiya/vo_DYJEQ002_2_yoimiya_05.wav" 
    
    def mock_ai_response(text, mode, temp_id=None):
        if mode == "Voice":
            # 强制回复音频
            window.add_bubble("", is_self=False, mode="Voice", audio_path=TEST_AUDIO_PATH)
        else:
            window.add_bubble(f"宵宫收到: {text}", is_self=False, mode="Text")

    window.user_sent_signal.connect(mock_ai_response)
    window.show()
    sys.exit(app.exec_())