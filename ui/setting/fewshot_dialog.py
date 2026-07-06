"""
Few-shot 示例编辑对话框 — JSON 格式编辑角色对话示例
"""

import json

from PyQt5.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout,
    QLabel, QTextEdit, QPushButton, QMessageBox
)

from ui.setting.colors import COLORS


class FewShotDialog(QDialog):
    """Few-shot 编辑器"""

    def __init__(self, few_shots: list, parent=None):
        super().__init__(parent)
        self.setWindowTitle("编辑对话示例 (Few-shot)")
        self.resize(600, 450)
        self.setMinimumSize(400, 300)
        self._result = []
        self._init_ui()
        self._load_data(few_shots)

    def _init_ui(self):
        layout = QVBoxLayout(self)

        hint = QLabel(
            "格式: JSON 数组，每项含 role（user/assistant）和 content（内容）\n"
            "示例: [{\"role\": \"user\", \"content\": \"你好\"}, "
            "{\"role\": \"assistant\", \"content\": \"你好呀~\"}]"
        )
        hint.setStyleSheet(
            f"color: {COLORS['text_hint']}; font-size: 12px; font-weight: bold;"
        )
        hint.setWordWrap(True)
        layout.addWidget(hint)

        self.editor = QTextEdit()
        self.editor.setPlaceholderText("在此输入 JSON 格式的对话示例...")
        self.editor.setStyleSheet(f"""
            QTextEdit {{
                font-family: "Consolas", "Microsoft YaHei", monospace;
                font-size: 13px;
                font-weight: normal;
                background-color: {COLORS['bg']};
                border: 2px solid {COLORS['border']};
                border-radius: 8px;
                padding: 12px;
            }}
            QTextEdit:focus {{
                border-color: {COLORS['primary']};
            }}
        """)
        layout.addWidget(self.editor)

        btn_layout = QHBoxLayout()
        btn_layout.addStretch()

        cancel_btn = QPushButton("取消")
        cancel_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {COLORS['bg_card']};
                color: {COLORS['text']};
                border: 2px solid {COLORS['border']};
                border-radius: 8px;
                padding: 8px 20px;
                font-weight: bold;
            }}
            QPushButton:hover {{
                background-color: {COLORS['bg_hover']};
            }}
        """)
        cancel_btn.clicked.connect(self.reject)

        save_btn = QPushButton("确定")
        save_btn.setStyleSheet(f"""
            QPushButton {{
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 {COLORS['gradient_start']}, stop:1 {COLORS['gradient_end']});
                color: white;
                border: none;
                border-radius: 8px;
                padding: 8px 24px;
                font-weight: bold;
            }}
            QPushButton:hover {{
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 {COLORS['gradient_end']}, stop:1 {COLORS['gradient_start']});
            }}
        """)
        save_btn.clicked.connect(self._on_accept)

        btn_layout.addWidget(cancel_btn)
        btn_layout.addWidget(save_btn)
        layout.addLayout(btn_layout)

    def _load_data(self, few_shots: list):
        formatted = json.dumps(few_shots, ensure_ascii=False, indent=2)
        self.editor.setPlainText(formatted)

    def _on_accept(self):
        text = self.editor.toPlainText().strip()
        if not text:
            self._result = []
            self.accept()
            return
        try:
            data = json.loads(text)
            if not isinstance(data, list):
                raise ValueError("必须是 JSON 数组")
            self._result = data
            self.accept()
        except (json.JSONDecodeError, ValueError) as e:
            QMessageBox.warning(self, "格式错误", f"JSON 格式不正确: {e}")

    def result(self) -> list:
        return self._result
