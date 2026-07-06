"""
角色配置 Tab — 角色选择、信息编辑、人物画像
"""

from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QFormLayout,
    QLabel, QLineEdit, QTextEdit, QPushButton, QComboBox,
    QGroupBox, QScrollArea, QFrame
)
from PyQt5.QtCore import Qt

from ui.setting.colors import COLORS


class CharacterTab(QWidget):
    """角色配置页"""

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

        # ---- 角色选择 ----
        select_title = QLabel("当前角色")
        select_title.setObjectName("section_title")
        layout.addWidget(select_title)

        select_group = QGroupBox("")
        select_layout = QHBoxLayout(select_group)
        select_layout.setSpacing(12)

        self.char_combo = QComboBox()
        self.char_combo.setMinimumWidth(160)

        self.add_btn = QPushButton("新建")
        self.add_btn.setObjectName("secondary")
        self.add_btn.setMaximumWidth(80)

        self.delete_btn = QPushButton("删除")
        self.delete_btn.setObjectName("danger")
        self.delete_btn.setMaximumWidth(80)

        select_layout.addWidget(QLabel("选择角色："))
        select_layout.addWidget(self.char_combo)
        select_layout.addStretch()
        select_layout.addWidget(self.add_btn)
        select_layout.addWidget(self.delete_btn)
        layout.addWidget(select_group)

        # ---- 角色信息 ----
        info_title = QLabel("角色信息")
        info_title.setObjectName("section_title")
        layout.addWidget(info_title)

        info_group = QGroupBox("")
        form_info = QFormLayout(info_group)
        form_info.setSpacing(12)

        self.key_edit = QLineEdit()
        self.key_edit.setPlaceholderText("英文标识，如 yoimiya、nahida")
        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText("中文显示名，如 宵宫、纳西妲")

        avatar_layout = QHBoxLayout()
        self.avatar_path = QLineEdit()
        self.avatar_path.setPlaceholderText("选择头像文件路径")
        self.avatar_btn = QPushButton("浏览")
        self.avatar_btn.setObjectName("secondary")
        self.avatar_btn.setMinimumWidth(80)
        avatar_layout.addWidget(self.avatar_path)
        avatar_layout.addWidget(self.avatar_btn)

        form_info.addRow("角色标识：", self.key_edit)
        form_info.addRow("显示名称：", self.name_edit)
        form_info.addRow("角色头像：", avatar_layout)
        layout.addWidget(info_group)

        # ---- 人物画像 ----
        prompt_title = QLabel("人物画像（定义角色的性格、说话风格和约束条件）")
        prompt_title.setObjectName("section_title")
        layout.addWidget(prompt_title)

        self.prompt_edit = QTextEdit()
        self.prompt_edit.setPlaceholderText(
            "# Role: 宵宫\n"
            "# Personality\n"
            "- 热情开朗，喜欢烟花和夏日祭\n\n"
            "# Constraints\n"
            "- 用第一人称说话\n"
            "- 不要提及自己是 AI"
        )
        self.prompt_edit.setMinimumHeight(140)
        layout.addWidget(self.prompt_edit)

        # ---- Few-shot ----
        fewshot_title = QLabel("对话示例 (Few-shot)")
        fewshot_title.setObjectName("section_title")
        layout.addWidget(fewshot_title)

        fewshot_group = QGroupBox("")
        fewshot_layout = QHBoxLayout(fewshot_group)
        self.fewshot_summary = QLabel("未加载")
        self.fewshot_summary.setObjectName("hint")
        self.edit_fewshot_btn = QPushButton("编辑示例")
        self.edit_fewshot_btn.setObjectName("secondary")
        self.edit_fewshot_btn.setMinimumWidth(100)
        fewshot_layout.addWidget(self.fewshot_summary)
        fewshot_layout.addStretch()
        fewshot_layout.addWidget(self.edit_fewshot_btn)
        layout.addWidget(fewshot_group)

        layout.addStretch()
        scroll.setWidget(inner)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(scroll)

    # ---- 数据接口（供 controller 调用） ----

    def fill_form(self, char_data: dict):
        """用角色数据填充表单"""
        self.key_edit.setText(char_data.get('char_key', ''))
        self.name_edit.setText(char_data.get('name', ''))
        self.avatar_path.setText(char_data.get('avatar', ''))
        self.prompt_edit.setPlainText(char_data.get('prompt', ''))

        few_shots = char_data.get('few_shots', [])
        if few_shots:
            pair_count = len(few_shots) // 2
            self.fewshot_summary.setText(
                f"已加载 {len(few_shots)} 条消息（约 {pair_count} 组对话）"
            )
        else:
            self.fewshot_summary.setText("暂无对话示例")

    def collect_form(self) -> dict:
        """收集表单数据"""
        return {
            'char_key': self.key_edit.text().strip(),
            'name': self.name_edit.text().strip(),
            'avatar': self.avatar_path.text().strip(),
            'prompt': self.prompt_edit.toPlainText(),
        }

    def clear_form(self):
        """清空表单（新建角色用）"""
        self.key_edit.clear()
        self.key_edit.setReadOnly(False)
        self.name_edit.clear()
        self.avatar_path.clear()
        self.prompt_edit.clear()
        self.fewshot_summary.setText("暂无对话示例")
