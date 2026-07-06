"""
设置主窗口 — 组装三个 Tab 和底部按钮
只负责界面组装，不含业务逻辑
"""

from PyQt5.QtWidgets import (
    QWidget, QTabWidget, QVBoxLayout, QHBoxLayout, QPushButton
)

from ui.setting.colors import COLORS
from ui.setting.api_tab import ApiTab
from ui.setting.character_tab import CharacterTab
from ui.setting.tts_tab import TtsTab


class SettingsWindow(QWidget):
    """桌宠设置窗口"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("设置")
        self.resize(700, 550)
        self.setMinimumSize(560, 480)
        self._setup_styles()
        self._init_ui()

    def _setup_styles(self):
        self.setStyleSheet(f"""
            QWidget {{
                background-color: {COLORS["bg"]};
                color: {COLORS["text"]};
                font-family: "Microsoft YaHei", sans-serif;
                font-size: 14px;
                font-weight: bold;
            }}
            QTabWidget::pane {{
                border: none;
                background: transparent;
                top: 0px;
                margin-bottom: 20px;
            }}
            QTabBar::tab {{
                background: {COLORS["bg_card"]};
                border: 2px solid {COLORS["border"]};
                border-radius: 10px 10px 0 0;
                padding: 12px 32px;
                margin: 0 6px 0 0;
                color: {COLORS["text_secondary"]};
                font-size: 14px;
                font-weight: bold;
            }}
            QTabBar::tab:selected {{
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 {COLORS["primary"]}, stop:1 {COLORS["secondary"]});
                color: white;
                border: 2px solid {COLORS["primary"]};
            }}
            QTabBar::tab:hover:!selected {{
                background-color: {COLORS["bg_hover"]};
                color: {COLORS["primary_dark"]};
                border-color: {COLORS["primary_light"]};
            }}
            QGroupBox {{
                background-color: {COLORS["bg_card"]};
                border: 2px solid {COLORS["border"]};
                border-radius: 10px;
                margin-top: 0px;
                padding: 16px;
            }}
            QGroupBox::title {{
                subcontrol-origin: margin;
                left: 0px;
                padding: 0px;
                color: transparent;
                font-size: 0px;
            }}
            QFormLayout QLabel {{
                background-color: transparent;
                color: {COLORS["text"]};
                font-size: 14px;
                font-weight: bold;
                padding: 0px;
                margin: 0px;
            }}
            QLineEdit {{
                background-color: {COLORS["bg"]};
                border: 2px solid {COLORS["border"]};
                border-radius: 8px;
                padding: 10px 14px;
                min-height: 22px;
                font-size: 14px;
                font-weight: bold;
            }}
            QLineEdit:focus {{
                border-color: {COLORS["primary"]};
                background-color: {COLORS["bg_card"]};
            }}
            QLineEdit::placeholder {{
                color: {COLORS["text_hint"]};
            }}
            QTextEdit {{
                background-color: {COLORS["bg"]};
                border: 2px solid {COLORS["border"]};
                border-radius: 8px;
                padding: 12px;
                font-size: 14px;
                font-weight: bold;
            }}
            QTextEdit:focus {{
                border-color: {COLORS["primary"]};
                background-color: {COLORS["bg_card"]};
            }}
            QComboBox {{
                background-color: {COLORS["bg"]};
                border: 2px solid {COLORS["border"]};
                border-radius: 8px;
                padding: 8px 12px;
                min-width: 120px;
                font-size: 14px;
                font-weight: bold;
            }}
            QComboBox:focus {{
                border-color: {COLORS["primary"]};
            }}
            QComboBox::drop-down {{
                border: none;
                width: 28px;
            }}
            QComboBox QAbstractItemView {{
                background-color: {COLORS["bg_card"]};
                border: 2px solid {COLORS["border"]};
                border-radius: 8px;
                selection-background-color: {COLORS["secondary_light"]};
                selection-color: {COLORS["text"]};
                padding: 4px;
                font-weight: bold;
            }}
            QPushButton {{
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 {COLORS["gradient_start"]}, stop:1 {COLORS["gradient_end"]});
                color: white;
                border: none;
                border-radius: 8px;
                padding: 10px 24px;
                font-size: 14px;
                font-weight: bold;
                min-width: 80px;
            }}
            QPushButton:hover {{
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 {COLORS["gradient_end"]}, stop:1 {COLORS["gradient_start"]});
                border: 2px solid {COLORS["primary"]};
            }}
            QPushButton:pressed {{
                background: {COLORS["primary_dark"]};
            }}
            QPushButton#secondary {{
                background-color: {COLORS["bg_card"]};
                color: {COLORS["text"]};
                border: 2px solid {COLORS["border"]};
            }}
            QPushButton#secondary:hover {{
                background-color: {COLORS["bg_hover"]};
                border-color: {COLORS["primary"]};
                color: {COLORS["primary_dark"]};
            }}
            QPushButton#danger {{
                background-color: {COLORS["bg_card"]};
                color: {COLORS["danger"]};
                border: 2px solid {COLORS["danger"]};
            }}
            QPushButton#danger:hover {{
                background-color: {COLORS["danger"]};
                color: white;
            }}
            QPushButton#success {{
                background-color: {COLORS["bg_card"]};
                color: {COLORS["success"]};
                border: 2px solid {COLORS["success"]};
            }}
            QPushButton#success:hover {{
                background-color: {COLORS["success"]};
                color: white;
            }}
            QLabel {{
                color: {COLORS["text"]};
                font-size: 14px;
                font-weight: bold;
                background-color: transparent;
            }}
            QLabel#hint {{
                color: {COLORS["text_secondary"]};
                font-size: 13px;
                font-weight: bold;
            }}
            QLabel#section_title {{
                color: {COLORS["primary_dark"]};
                font-size: 18px;
                font-weight: bold;
                padding-left: 6px;
                background-color: transparent;
            }}
            QScrollArea {{
                border: none;
                background: transparent;
            }}
            QScrollBar:vertical {{
                background: transparent;
                width: 0px;
                border: none;
            }}
            QScrollBar::handle:vertical {{
                background: transparent;
                border: none;
            }}
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
                height: 0px;
            }}
            QScrollBar:horizontal {{
                background: transparent;
                height: 0px;
                border: none;
            }}
        """)

    def _init_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(20, 16, 20, 20)
        main_layout.setSpacing(20)

        # Tabs
        self.api_tab = ApiTab()
        self.character_tab = CharacterTab()
        self.tts_tab = TtsTab()

        self.tabs = QTabWidget()
        self.tabs.addTab(self.api_tab, "API 配置")
        self.tabs.addTab(self.character_tab, "角色配置")
        self.tabs.addTab(self.tts_tab, "语音配置")
        main_layout.addWidget(self.tabs)

        # 底部按钮
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()

        self.cancel_btn = QPushButton("取消")
        self.cancel_btn.setObjectName("secondary")
        self.cancel_btn.clicked.connect(self.close)

        self.save_btn = QPushButton("保存设置")
        self.save_btn.setMinimumWidth(100)

        btn_layout.addWidget(self.cancel_btn)
        btn_layout.addSpacing(8)
        btn_layout.addWidget(self.save_btn)
        main_layout.addLayout(btn_layout)
