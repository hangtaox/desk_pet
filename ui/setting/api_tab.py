"""
API 供应商配置 Tab — 动态增删 LLM 供应商
"""

from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QFormLayout,
    QLabel, QLineEdit, QPushButton, QGroupBox, QScrollArea, QFrame
)
from PyQt5.QtCore import Qt

from ui.setting.colors import COLORS


class ApiTab(QWidget):
    """API 供应商配置页"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.provider_widgets = []
        self._init_ui()

    def _init_ui(self):
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setFrameShape(QFrame.NoFrame)

        inner = QWidget()
        layout = QVBoxLayout(inner)
        layout.setContentsMargins(5, 20, 5, 10)
        layout.setSpacing(20)

        self.providers_container = QVBoxLayout()
        self.providers_container.setSpacing(20)
        layout.addLayout(self.providers_container)

        # 初始占位
        self.add_provider_row()
        self.add_provider_row()

        hint = QLabel("（配置 LLM 供应商信息，用于 AI 对话和日记生成功能）")
        hint.setObjectName("hint")
        layout.addWidget(hint)

        btn_layout = QHBoxLayout()
        btn_layout.addStretch()

        self.add_btn = QPushButton("添加供应商")
        self.add_btn.setObjectName("success")

        self.del_btn = QPushButton("删除供应商")
        self.del_btn.setObjectName("danger")

        btn_layout.addWidget(self.add_btn)
        btn_layout.addSpacing(12)
        btn_layout.addWidget(self.del_btn)
        layout.addLayout(btn_layout)

        layout.addStretch()
        scroll.setWidget(inner)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(scroll)

    # ---- 控件操作（供 controller 调用） ----

    def add_provider_row(self):
        """添加一组供应商输入框"""
        index = len(self.provider_widgets) + 1
        title = QLabel(f"供应商 {index}")
        title.setObjectName("section_title")

        group = QGroupBox("")
        form = QFormLayout(group)
        form.setSpacing(12)

        name_edit = QLineEdit()
        name_edit.setPlaceholderText("如：DeepSeek")
        url_edit = QLineEdit()
        url_edit.setPlaceholderText("如：https://api.deepseek.com")
        key_edit = QLineEdit()
        key_edit.setPlaceholderText("输入 API Key")
        key_edit.setEchoMode(QLineEdit.Password)

        form.addRow("供应商名称：", name_edit)
        form.addRow("请求地址：", url_edit)
        form.addRow("API Key：", key_edit)

        self.providers_container.addWidget(title)
        self.providers_container.addWidget(group)

        self.provider_widgets.append({
            'title': title,
            'group': group,
            'name': name_edit,
            'url': url_edit,
            'key': key_edit,
        })

    def remove_provider_row(self):
        """删除最后一组供应商输入框"""
        if len(self.provider_widgets) <= 1:
            return
        w = self.provider_widgets.pop()
        w['title'].deleteLater()
        w['group'].deleteLater()

    def clear_provider_rows(self):
        """清空所有供应商控件"""
        for w in self.provider_widgets:
            w['title'].deleteLater()
            w['group'].deleteLater()
        self.provider_widgets.clear()

    def collect_data(self) -> list:
        """收集 UI 输入的供应商数据"""
        result = []
        for w in self.provider_widgets:
            name = w['name'].text().strip()
            if name:
                result.append({
                    'name': name,
                    'url': w['url'].text().strip(),
                    'api_key': w['key'].text().strip(),
                })
        return result

    def fill_data(self, providers: list):
        """用数据填充供应商列表"""
        self.clear_provider_rows()
        for p in providers:
            self.add_provider_row()
            w = self.provider_widgets[-1]
            w['name'].setText(p.get('name', ''))
            w['url'].setText(p.get('url', ''))
            w['key'].setText(p.get('api_key', ''))
