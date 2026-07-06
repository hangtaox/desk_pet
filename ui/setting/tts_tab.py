"""
语音配置 Tab — TTS 模型、参考音频、语言语速设置
"""

from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QFormLayout,
    QLabel, QLineEdit, QPushButton, QComboBox,
    QGroupBox, QScrollArea, QFrame
)
from PyQt5.QtCore import Qt

from ui.setting.colors import COLORS


class TtsTab(QWidget):
    """语音配置页"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._init_ui()

    def _init_ui(self):
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setFrameShape(QFrame.NoFrame)

        inner = QWidget()
        layout = QVBoxLayout(inner)
        layout.setContentsMargins(8, 20, 8, 8)
        layout.setSpacing(20)

        # ---- TTS 开关 ----
        enable_title = QLabel("语音合成")
        enable_title.setObjectName("section_title")
        layout.addWidget(enable_title)

        enable_group = QGroupBox("")
        enable_layout = QHBoxLayout(enable_group)
        self.enable_combo = QComboBox()
        self.enable_combo.addItems(["启用", "禁用"])
        self.enable_combo.setMaximumWidth(120)
        enable_layout.addWidget(QLabel("TTS 功能："))
        enable_layout.addWidget(self.enable_combo)
        enable_layout.addStretch()
        layout.addWidget(enable_group)

        # ---- 模型路径 ----
        model_title = QLabel("模型配置")
        model_title.setObjectName("section_title")
        layout.addWidget(model_title)

        model_group = QGroupBox("")
        form_model = QFormLayout(model_group)
        form_model.setSpacing(12)

        self.t2s_path = QLineEdit()
        self.t2s_path.setPlaceholderText("选择 GPT 模型文件 (.ckpt)")
        self.vits_path = QLineEdit()
        self.vits_path.setPlaceholderText("选择 SoVITS 模型文件 (.pth)")

        t2s_layout = QHBoxLayout()
        t2s_layout.addWidget(self.t2s_path)
        self.t2s_btn = QPushButton("浏览")
        self.t2s_btn.setObjectName("secondary")
        self.t2s_btn.setMinimumWidth(80)
        t2s_layout.addWidget(self.t2s_btn)

        vits_layout = QHBoxLayout()
        vits_layout.addWidget(self.vits_path)
        self.vits_btn = QPushButton("浏览")
        self.vits_btn.setObjectName("secondary")
        self.vits_btn.setMinimumWidth(80)
        vits_layout.addWidget(self.vits_btn)

        form_model.addRow("T2S 模型：", t2s_layout)
        form_model.addRow("VITS 模型：", vits_layout)
        layout.addWidget(model_group)

        # ---- 参考音频 ----
        ref_title = QLabel("参考音频")
        ref_title.setObjectName("section_title")
        layout.addWidget(ref_title)

        ref_group = QGroupBox("")
        form_ref = QFormLayout(ref_group)
        form_ref.setSpacing(12)

        self.ref_audio = QLineEdit()
        self.ref_audio.setPlaceholderText("选择参考音频文件 (.wav)")
        self.ref_text = QLineEdit()
        self.ref_text.setPlaceholderText("输入参考音频对应的文本")

        ref_audio_layout = QHBoxLayout()
        ref_audio_layout.addWidget(self.ref_audio)
        self.ref_btn = QPushButton("浏览")
        self.ref_btn.setObjectName("secondary")
        self.ref_btn.setMinimumWidth(80)
        ref_audio_layout.addWidget(self.ref_btn)

        form_ref.addRow("参考音频：", ref_audio_layout)
        form_ref.addRow("参考文本：", self.ref_text)
        layout.addWidget(ref_group)

        # ---- 语言 ----
        lang_title = QLabel("语言设置")
        lang_title.setObjectName("section_title")
        layout.addWidget(lang_title)

        lang_group = QGroupBox("")
        lang_layout = QHBoxLayout(lang_group)
        self.lang_combo = QComboBox()
        self.lang_combo.addItems(["中文", "英文", "日文"])
        self.lang_combo.setMaximumWidth(120)
        lang_layout.addWidget(QLabel("合成语言："))
        lang_layout.addWidget(self.lang_combo)
        lang_layout.addStretch()
        layout.addWidget(lang_group)

        # ---- 语速 ----
        speed_title = QLabel("语速设置")
        speed_title.setObjectName("section_title")
        layout.addWidget(speed_title)

        speed_group = QGroupBox("")
        speed_layout = QHBoxLayout(speed_group)
        self.speed_combo = QComboBox()
        self.speed_combo.addItems(["慢速", "正常", "快速"])
        self.speed_combo.setMaximumWidth(120)
        speed_layout.addWidget(QLabel("语速："))
        speed_layout.addWidget(self.speed_combo)
        speed_layout.addStretch()
        layout.addWidget(speed_group)

        # ---- 测试 ----
        test_layout = QHBoxLayout()
        test_layout.addStretch()
        self.test_btn = QPushButton("测试语音")
        self.test_btn.setObjectName("secondary")
        test_layout.addWidget(self.test_btn)
        layout.addLayout(test_layout)

        layout.addStretch()
        scroll.setWidget(inner)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(scroll)

    # ---- 数据接口（供 controller 调用） ----

    def fill_data(self, tts: dict):
        """用 TTS 配置填充控件"""
        self.enable_combo.setCurrentText("启用" if tts.get('enabled', True) else "禁用")
        self.t2s_path.setText(tts.get('t2s_model_path', ''))
        self.vits_path.setText(tts.get('vits_model_path', ''))
        self.ref_audio.setText(tts.get('ref_audio_path', ''))
        self.ref_text.setText(tts.get('ref_text', ''))
        self.lang_combo.setCurrentText(tts.get('language', '中文'))
        self.speed_combo.setCurrentText(tts.get('speed', '正常'))

    def collect_data(self) -> dict:
        """收集 TTS 配置"""
        return {
            'enabled': self.enable_combo.currentText() == '启用',
            't2s_model_path': self.t2s_path.text().strip(),
            'vits_model_path': self.vits_path.text().strip(),
            'ref_audio_path': self.ref_audio.text().strip(),
            'ref_text': self.ref_text.text().strip(),
            'language': self.lang_combo.currentText(),
            'speed': self.speed_combo.currentText(),
        }
