"""
应用主控制器 - 总调度中心
管理整个应用的生命周期和模块间通信
"""
import sys
import os
import json
from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import QThread, pyqtSignal
from utils.logger import logger

from ui.log.register_ui import RegisterWindow
from ui.log.users_log_ui import LoginWindow
from ui.app.app_ui import DeskPetWindow
from ui.chat.ui_qt import ChatWindow
from ui.setting.settings_window import SettingsWindow
from controller.setting_controller import SettingController

from controller.auth_controller import AuthController
from controller.diary_controller import DiaryController
from controller.chat_controller import ChatController


class HistoryLoadWorker(QThread):
    """后台线程：加载聊天历史，避免 HTTP 请求阻塞主线程（GIF 动画）"""
    loaded = pyqtSignal(list)   # 发送加载好的消息列表
    error = pyqtSignal(str)

    def __init__(self, chat_controller):
        super().__init__()
        self.chat_controller = chat_controller

    def run(self):
        try:
            sessions = self.chat_controller.get_user_sessions()
            sessions.sort(key=lambda x: x.get('create_time', ''))

            all_messages = []
            for session in sessions:
                messages = self.chat_controller.load_session_messages(session['id'])
                all_messages.extend(messages)

            all_messages.sort(key=lambda x: x.get('create_time', ''))
            self.loaded.emit(all_messages)
        except Exception as e:
            self.error.emit(str(e))


class AppController:
    """应用主控制器"""
    
    def __init__(self):
        self.app = QApplication(sys.argv)
        
        # 初始化UI窗口
        self.login_window = LoginWindow()
        self.register_window = RegisterWindow()
        self.deskpet_window = DeskPetWindow()
        self.chat_window = ChatWindow()
        self.settings_window = SettingsWindow()
        self.setting_controller = SettingController(self.settings_window)

        # 初始化子控制器
        self.auth_controller = AuthController(
            login_window=self.login_window,
            register_window=self.register_window
        )
        self.diary_controller = DiaryController()
        
        # 初始化聊天控制器
        self.chat_controller = ChatController()
        
        # 当前状态
        self.current_user = None
        
        # 设置信号连接
        self._setup_signals()
        
    def _setup_signals(self):
        """设置UI事件信号连接"""
        # 登录/注册界面
        self.login_window.register_button.clicked.connect(self.show_register)
        self.login_window.login_button.clicked.connect(self.handle_login)
        self.register_window.register_button.clicked.connect(self.handle_register)
        self.register_window.back_button.clicked.connect(self.show_login)
        
        # 桌宠主界面
        self.deskpet_window.chat_button.clicked.connect(self.show_chat)
        self.deskpet_window.look_button.clicked.connect(self.handle_diary_button)
        self.deskpet_window.setting_button.clicked.connect(self.show_settings)

        # 设置窗口
        self.settings_window.save_btn.clicked.connect(self.handle_save_settings)
   
        # 聊天界面
        self.chat_window.user_sent_signal.connect(self.chat_controller.handle_user_message)
        self.chat_controller.ai_response_ready.connect(self.on_ai_response)
        self.chat_controller.ai_response_error.connect(self.on_ai_error)
        self.chat_controller.message_id_updated.connect(self.on_message_id_updated)
        self.chat_window.close_to_deskpet_signal.connect(self.return_to_deskpet)
        self.chat_window.delete_session_signal.connect(self.handle_delete_session)
        self.chat_window.delete_message_signal.connect(self.handle_delete_message)

        # 日记模块
        self.diary_controller.diary_window_ready.connect(self._show_diary_window)
        self.diary_controller.diary_window_close.connect(self._on_diary_window_closed)
        
    def run(self):
        """启动应用"""
        self.login_window.show()
        return self.app.exec_()
    
    # ========== 界面切换 ==========
    
    def show_login(self):
        """显示登录界面"""
        self.register_window.close()
        self.login_window.show()
    
    def show_register(self):
        """显示注册界面"""
        self.login_window.close()
        self.register_window.show()
    
    def show_deskpet(self):
        """显示桌宠主界面"""
        self.login_window.close()
        self.register_window.close()
        self.deskpet_window.show()
        
        # 启动窥屏记录
        if self.current_user:
            self.diary_controller.set_user(self.current_user['id'])
            self.diary_controller.start_peek()
    
    def show_chat(self):
        """显示聊天界面"""
        if not self.current_user:
            return

        # 设置聊天控制器的用户ID
        self.chat_controller.user_id = self.current_user['id']

        # 应用主题 + 立即显示窗口（不阻塞 GIF 动画）
        self._apply_chat_theme()
        self.deskpet_window.hide()
        self.chat_window.show()

        # 初始化语音控制器（首次进入聊天时连线）
        self._init_voice_controller()

        # 后台加载聊天历史
        self._load_chat_history_async()
    
    def show_settings(self):
        """显示设置窗口"""
        self.setting_controller.load_settings()
        self.settings_window.show()

    def handle_save_settings(self):
        """处理设置保存"""
        try:
            self.setting_controller.save_settings()
            self.settings_window.close()
        except Exception as e:
            from PyQt5.QtWidgets import QMessageBox
            QMessageBox.warning(self.settings_window, "保存失败", f"保存设置时出错: {e}")

    def return_to_deskpet(self):
        """从聊天界面返回桌宠主界面"""
        self.chat_window.hide()
        self.deskpet_window.show()

    def _show_diary_window(self, diary_window):
        """日记控制器请求显示日记窗口"""
        diary_window.show()

    def _on_diary_window_closed(self):
        """日记窗口关闭回调"""
        # 如果桌宠窗口还显示着就不用管，否则恢复桌宠窗口
        pass
    
    # ========== 业务处理 ==========
    
    def handle_login(self):
        """处理登录"""
        user = self.auth_controller.login()
        if user:
            self.current_user = user
            self.show_deskpet()
    
    def handle_register(self):
        """处理注册"""
        success = self.auth_controller.register()
        if success:
            self.show_login()
    
    def handle_diary_button(self):
        """处理"偷看日记"按钮点击 → 委托给 DiaryController"""
        self.diary_controller.handle_diary_button()
    
    def on_ai_response(self, temp_id, response, ai_msg_id):
        """AI回复生成完成。Voice 模式下自动合成语音回复"""
        # 先显示文字气泡
        self.chat_window.add_bubble(response, is_self=False, mode="Text", msg_id=ai_msg_id)

        # Voice 模式：后台合成 TTS 语音
        if self.chat_window.current_mode == "Voice":
            self._speak_response(response)
    
    def on_ai_error(self, temp_id, error):
        """AI回复生成出错"""
        from PyQt5.QtWidgets import QMessageBox
        QMessageBox.warning(self.chat_window, "错误", f"获取回复失败: {error}")

    def on_message_id_updated(self, temp_id, real_id):
        """将 UI 中用户气泡的临时 ID 替换为服务器返回的真实 ID"""
        self.chat_window.update_bubble_id(temp_id, real_id)

    def handle_delete_session(self, session_row):
        """删除会话（通过 UI 中的行索引定位）"""
        sessions = self.chat_controller.get_user_sessions()
        sessions.sort(key=lambda x: x.get('create_time', ''))
        if session_row < 0 or session_row >= len(sessions):
            return
        session_id = sessions[session_row]['id']
        success = self.chat_controller.delete_session(session_id)
        if success:
            self.chat_window.message_list.clear()
            self._load_chat_history_async()

    def handle_delete_message(self, msg_id, item):
        """删除单条消息"""
        success = self.chat_controller.delete_message(msg_id)
        if success:
            row = self.chat_window.message_list.row(item)
            self.chat_window.message_list.takeItem(row)
    
    # ========== 语音控制器 ==========

    def _init_voice_controller(self):
        """初始化语音控制器并连线到聊天窗口（首次调用时创建，后续跳过）"""
        if hasattr(self, '_voice_controller') and self._voice_controller is not None:
            self._voice_controller._user_id = self.current_user['id']
            return

        api_key = self._get_dashscope_key()
        if not api_key:
            logger.warning("[AppController] 未配置 DashScope API Key，语音功能不可用")
            return

        voice_id = self._get_voice_id()

        from controller.voice_controller import VoiceController
        from service.chat.chat_service import ChatService

        self._voice_controller = VoiceController(
            chat_service=ChatService(),
            voice_id=voice_id,
            api_key=api_key,
            user_id=self.current_user['id'],
            character_key="yoimiya",
            recorder_mode="hold",
        )

        vc = self._voice_controller
        cw = self.chat_window

        # ── 语音转文字按钮 → ASR → LLM → TTS 回复 ──
        cw.btn_voice_to_text.recording_started.connect(vc.start_recording)
        cw.btn_voice_to_text.recording_finished.connect(vc.stop_recording)

        # ── 发送语音按钮 → 录音 → 发语音消息（复用同一 VC）──
        cw.btn_voice_audio.recording_started.connect(vc.start_recording)
        cw.btn_voice_audio.recording_finished.connect(vc.stop_recording)

        # ── ASR 结果 → 显示用户文字气泡 ──
        vc.voice_text_ready.connect(
            lambda text: cw.add_bubble(text, is_self=True, mode="Text")
        )

        # ── AI 回复 → 显示 AI 文字气泡 ──
        vc.voice_ai_text_ready.connect(
            lambda text: cw.add_bubble(text, is_self=False, mode="Text")
        )

        # ── 合并音频就绪 → 添加单个 VoiceBubble ──
        def _on_merged_audio(audio_path):
            cw.add_bubble("", is_self=False, mode="Voice", audio_path=audio_path)
            logger.info(f"[Voice] 音频已合并，渲染单气泡: {audio_path}")

        vc.voice_merged_audio.connect(_on_merged_audio)

        # ── 错误处理 ──
        vc.voice_error.connect(lambda msg: logger.error(f"[Voice] 错误: {msg}"))

        logger.info(f"[AppController] 语音控制器已就绪 (voice_id={'已加载' if voice_id else '未配置'})")

    def _get_dashscope_key(self) -> str:
        """从 config.json 获取 DashScope API Key（ASR + TTS 共用）"""
        try:
            from utils.config_loader import get_asr_config
            key = get_asr_config().get('api_key', '')
            if key:
                return key
        except Exception:
            pass
        return os.environ.get('DASHSCOPE_API_KEY', '')

    def _get_voice_id(self) -> str:
        """从缓存文件获取已注册的 voice_id"""
        cache_path = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            'assets', 'tts', 'voice_cache', 'default_character.json'
        )
        if os.path.exists(cache_path):
            with open(cache_path, 'r', encoding='utf-8') as f:
                return json.load(f).get('voice_id', '')
        return ""

    # ========== Voice 模式：文字 → 语音回复 ==========

    def _speak_response(self, text: str):
        """Voice 模式：切句 → LLM 生成 TTS 参数 → 合成语音 → 显示 VoiceBubble"""
        voice_id = self._get_voice_id()
        api_key = self._get_dashscope_key()
        if not voice_id or not api_key:
            logger.warning("[TTS] 缺少 voice_id 或 api_key，跳过语音合成")
            return

        from service.tts.tts_param_generator import generate_tts_params
        from service.tts.tts_worker import TTSWorker

        # 1. LLM 切句 + 生成 TTS 参数（一次性完成）
        result = generate_tts_params(
            full_text=text,
            character_key="yoimiya",
        )
        if not result:
            return
        sentence_texts = [r["text"].strip() for r in result if r.get("text", "").strip()]
        if not sentence_texts:
            return

        # 2. TTS 合成
        cw = self.chat_window
        self._tts_worker = TTSWorker(
            sentences=sentence_texts,
            tts_params=result,
            voice_id=voice_id,
            api_key=api_key,
        )

        # 音频收集 → 全部完成后合并 + 单个 VoiceBubble
        self._pending_audio_speak = []

        def _on_audio(idx, path):
            self._pending_audio_speak.append((idx, path))

        def _on_done():
            if not self._pending_audio_speak:
                return
            self._pending_audio_speak.sort(key=lambda x: x[0])
            audio_files = [path for _, path in self._pending_audio_speak]
            self._pending_audio_speak.clear()

            # 合并音频文件
            from service.tts.tts_service import concat_wav_files
            merged_dir = os.path.dirname(audio_files[0])
            merged_path = os.path.join(merged_dir, "merged_speak.wav")
            try:
                merged = concat_wav_files(audio_files, merged_path)
                cw.add_bubble("", is_self=False, mode="Voice", audio_path=merged)
                logger.info(f"[TTS Speak] 音频已合并 ({len(audio_files)} 句)，路径: {merged}")
            except Exception as e:
                logger.error(f"[TTS Speak] 合并失败: {e}，降级使用第一句")
                cw.add_bubble("", is_self=False, mode="Voice", audio_path=audio_files[0])

        self._tts_worker.sentence_done.connect(_on_audio)
        self._tts_worker.all_done.connect(_on_done)
        self._tts_worker.start()

    # ========== 辅助方法 ==========
    
    def _load_chat_history_async(self):
        """在后台线程加载聊天历史（不阻塞主线程 GIF 动画）"""
        self.history_worker = HistoryLoadWorker(self.chat_controller)
        self.history_worker.loaded.connect(self._on_history_loaded)
        self.history_worker.error.connect(lambda e: logger.error(f"[HistoryLoad] 加载失败: {e}"))
        self.history_worker.start()

    def _on_history_loaded(self, all_messages):
        """后台加载完成后，渲染消息气泡到 UI"""
        self.chat_window.message_list.clear()
        for msg in all_messages:
            is_self = (msg['role'] == 'user')
            mode = msg.get('msg_type', 'text')
            self.chat_window.add_bubble(
                msg['content'],
                is_self=is_self,
                mode=mode.capitalize(),
                msg_id=msg['id']
            )
    
    def _apply_chat_theme(self):
        """应用聊天主题"""
        default_theme = {
            "name": "长野原宵宫",
            "bg_image": "./assets/picture/yoimiya_bg.png",
            "sidebar_bg": "./assets/picture/sidebar_bg.png",
            "avatar": "./assets/picture/avatar_yoimiya.png",
            "primary_color": "#FF5E5B",
            "accent_color": "#FFC857",
            "text_color": "#4e342e",
            "send_btn_start": "#ff9966",
            "send_btn_end": "#ff5e62"
        }
        self.chat_window.apply_theme(default_theme)
    
    def shutdown(self):
        """应用关闭时的清理"""
        self.diary_controller.stop_peek()
        logger.info("[AppController] 应用已关闭")


if __name__ == '__main__':
    controller = AppController()
    try:
        sys.exit(controller.run())
    finally:
        controller.shutdown()
