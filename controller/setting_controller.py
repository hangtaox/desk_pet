"""
设置模块控制器 — 编排 UI 与 Service 之间的业务逻辑
==================================================

职责:
    1. 连接 UI 控件信号到业务处理方法
    2. 从 Service 层读数据 → 填充 UI
    3. 从 UI 收集数据 → 调用 Service 层写回
    4. 角色管理、Few-shot 编辑、文件浏览等交互逻辑
"""

from PyQt5.QtWidgets import QFileDialog, QMessageBox

from service.setting.config_io import (
    read_providers, write_providers,
    read_tts, write_tts,
)
from service.setting.character_io import (
    read_characters, write_character, delete_character,
)
from ui.setting.fewshot_dialog import FewShotDialog


class SettingController:
    """设置模块业务控制器"""

    def __init__(self, window):
        """
        Args:
            window: SettingsWindow 实例
        """
        self._w = window
        self._characters_data = []  # 角色数据缓存
        self._connect_signals()

    # ==================== 信号连接 ====================

    def _connect_signals(self):
        w = self._w

        # 角色 Tab
        w.character_tab.char_combo.currentIndexChanged.connect(self._on_char_selected)
        w.character_tab.add_btn.clicked.connect(self._on_add_character)
        w.character_tab.delete_btn.clicked.connect(self._on_delete_character)
        w.character_tab.avatar_btn.clicked.connect(self._on_browse_avatar)
        w.character_tab.edit_fewshot_btn.clicked.connect(self._on_edit_fewshot)

        # API Tab
        w.api_tab.add_btn.clicked.connect(w.api_tab.add_provider_row)
        w.api_tab.del_btn.clicked.connect(w.api_tab.remove_provider_row)

        # TTS Tab — 浏览按钮
        w.tts_tab.t2s_btn.clicked.connect(self._on_browse_t2s)
        w.tts_tab.vits_btn.clicked.connect(self._on_browse_vits)
        w.tts_tab.ref_btn.clicked.connect(self._on_browse_ref_audio)
        w.tts_tab.test_btn.clicked.connect(self._on_test_tts)

    # ==================== 数据加载 ====================

    def load_settings(self):
        """打开设置窗口时，加载所有配置 → UI"""
        self._load_providers()
        self._load_characters()
        self._load_tts()

    def _load_providers(self):
        providers = read_providers()
        if providers:
            self._w.api_tab.fill_data(providers)

    def _load_characters(self):
        w = self._w
        self._characters_data = read_characters()

        w.character_tab.char_combo.blockSignals(True)
        w.character_tab.char_combo.clear()
        for ch in self._characters_data:
            w.character_tab.char_combo.addItem(ch.get('name', ch['char_key']))
        w.character_tab.char_combo.blockSignals(False)

        if self._characters_data:
            w.character_tab.char_combo.setCurrentIndex(0)
            w.character_tab.fill_form(self._characters_data[0])

    def _load_tts(self):
        tts = read_tts()
        self._w.tts_tab.fill_data(tts)

    # ==================== 数据保存 ====================

    def save_settings(self):
        """保存所有配置"""
        self._save_providers()
        self._save_current_character()
        self._save_tts()

    def _save_providers(self):
        data = self._w.api_tab.collect_data()
        write_providers(data)

    def _save_current_character(self):
        form = self._w.character_tab.collect_form()
        char_key = form['char_key']
        if not char_key:
            return

        # 合并缓存的 few_shots（编辑后暂存在内存中）
        cached = self._find_cached(char_key)
        if cached:
            form['few_shots'] = cached.get('few_shots', [])

        write_character(char_key, form)

    def _save_tts(self):
        data = self._w.tts_tab.collect_data()
        write_tts(data)

    # ==================== 角色管理 ====================

    def _find_cached(self, char_key: str):
        for ch in self._characters_data:
            if ch['char_key'] == char_key:
                return ch
        return None

    def _on_char_selected(self, index: int):
        if index >= 0 and index < len(self._characters_data):
            self._w.character_tab.fill_form(self._characters_data[index])

    def _on_add_character(self):
        w = self._w.character_tab
        w.char_combo.blockSignals(True)
        w.char_combo.setCurrentIndex(-1)
        w.char_combo.blockSignals(False)
        w.clear_form()

    def _on_delete_character(self):
        index = self._w.character_tab.char_combo.currentIndex()
        if index < 0 or index >= len(self._characters_data):
            return
        char_key = self._characters_data[index]['char_key']
        delete_character(char_key)
        self._load_characters()

    def _on_browse_avatar(self):
        path, _ = QFileDialog.getOpenFileName(
            self._w, "选择头像", "",
            "图片文件 (*.png *.jpg *.jpeg *.gif *.bmp)"
        )
        if path:
            self._w.character_tab.avatar_path.setText(path)

    # ==================== Few-shot 编辑 ====================

    def _on_edit_fewshot(self):
        w = self._w.character_tab
        index = w.char_combo.currentIndex()

        if 0 <= index < len(self._characters_data):
            few_shots = self._characters_data[index].get('few_shots', [])
        else:
            few_shots = []

        dialog = FewShotDialog(few_shots, self._w)
        if dialog.exec_() == FewShotDialog.Accepted:
            new_data = dialog.result()
            if 0 <= index < len(self._characters_data):
                self._characters_data[index]['few_shots'] = new_data
            # 更新摘要
            if new_data:
                w.fewshot_summary.setText(
                    f"已加载 {len(new_data)} 条消息（约 {len(new_data) // 2} 组对话）"
                )
            else:
                w.fewshot_summary.setText("暂无对话示例")

    # ==================== TTS 文件浏览 ====================

    def _on_browse_t2s(self):
        path, _ = QFileDialog.getOpenFileName(
            self._w, "选择 T2S 模型", "",
            "模型文件 (*.ckpt *.pth);;所有文件 (*)"
        )
        if path:
            self._w.tts_tab.t2s_path.setText(path)

    def _on_browse_vits(self):
        path, _ = QFileDialog.getOpenFileName(
            self._w, "选择 VITS 模型", "",
            "模型文件 (*.pth *.ckpt);;所有文件 (*)"
        )
        if path:
            self._w.tts_tab.vits_path.setText(path)

    def _on_browse_ref_audio(self):
        path, _ = QFileDialog.getOpenFileName(
            self._w, "选择参考音频", "",
            "音频文件 (*.wav *.mp3 *.flac);;所有文件 (*)"
        )
        if path:
            self._w.tts_tab.ref_audio.setText(path)

    def _on_test_tts(self):
        QMessageBox.information(
            self._w, "测试语音",
            "语音测试功能将在接入 TTS 引擎后开放。\n"
            "当前已保存的 TTS 配置将在后续版本中生效。"
        )
