"""
日记控制器 v3 — 日记模块业务调度中心
负责：日记生成调度、动画协调、UI 容器管理

解耦后精简版：
- UI 窗口     → ui/diary/diary_window.py
- 动画/日记本 → ui/diary/diary_animation.py, diary_widget.py
- 后端逻辑   → service/diary/diary_service.py
- 工作线程   → service/diary/diary_worker.py
- 工具函数   → utils/date_utils.py
"""
from datetime import date
from threading import Thread

from PyQt5.QtCore import QObject, QTimer, pyqtSignal
from utils.logger import logger
from PyQt5.QtWidgets import QWidget, QVBoxLayout, QStackedWidget

from service.peek_screen.peek_service import PeekService
from service.diary.diary_service import DiaryService
from service.diary.diary_worker import DiaryGenerationWorker, DiaryQueryWorker
from ui.diary.diary_animation import DiaryAnimationPlayer, ANIMATION_FLIP, ANIMATION_BLANK
from ui.diary.diary_widget import DiaryNotebookWidget
from ui.diary.diary_window import DiaryWindow
from utils.date_utils import format_date_display


class DiaryController(QObject):
    """
    日记控制器 — 日记模块的总调度

    职责：处理日记按钮点击、控制异步生成流程、管理动画切换、流程锁防重入

    对外信号：
    - diary_window_ready(QWidget): 日记窗口已准备好，请显示
    - diary_window_close():        日记窗口已关闭
    """

    diary_window_ready = pyqtSignal(QWidget)
    diary_window_close = pyqtSignal()

    # ── 内部跨线程信号 ──
    _dates_loaded = pyqtSignal(list)
    _navigate_result = pyqtSignal(str, object)
    _regenerate_done = pyqtSignal(dict)
    _regenerate_error = pyqtSignal(str)

    def __init__(self, user_id=None, character_key="yoimiya"):
        super().__init__()
        self.user_id = user_id
        self.character_key = character_key

        # ── 服务层 ──
        self.peek_service = PeekService(user_id)
        self.diary_service = DiaryService()

        # ── 流程状态 ──
        self._flow_active = False
        self._mode = None           # "existing" | "generating" | "final_blank"
        self._generated_diary = None
        self._generation_error = None
        self._existing_diary = None
        self._current_date = None
        self._available_dates = []
        self._stale_info = None

        # ── 工作线程引用 ──
        self.generation_worker = None
        self.query_worker = None
        self._regenerate_thread = None

        # ── 跨线程信号连接 ──
        self._dates_loaded.connect(self._on_dates_loaded)
        self._navigate_result.connect(self._on_navigate_result)
        self._regenerate_done.connect(self._on_regenerate_done)
        self._regenerate_error.connect(self._on_regenerate_error)

        self._setup_ui()

    # ═══════════════════════════════════════════════════════════════
    # UI 搭建
    # ═══════════════════════════════════════════════════════════════

    def _setup_ui(self):
        self.diary_window = DiaryWindow()
        self.diary_window.window_closed.connect(self._on_window_closed)

        layout = QVBoxLayout(self.diary_window)
        layout.setContentsMargins(0, 0, 0, 0)

        self.stack = QStackedWidget()
        layout.addWidget(self.stack)

        self.animation_player = DiaryAnimationPlayer()
        self.stack.addWidget(self.animation_player)
        self.animation_player.animation_finished.connect(self._on_animation_finished)
        self.animation_player.loop_cycle_done.connect(self._on_loop_cycle_done)

        self.notebook = DiaryNotebookWidget()
        self.stack.addWidget(self.notebook)
        self.notebook.date_nav_prev.connect(lambda: self._navigate_date_offset(-1))
        self.notebook.date_nav_next.connect(lambda: self._navigate_date_offset(+1))
        self.notebook.regenerate_requested.connect(self._handle_regenerate)

    # ═══════════════════════════════════════════════════════════════
    # 窥屏服务
    # ═══════════════════════════════════════════════════════════════

    def start_peek(self):
        self.peek_service.start()

    def stop_peek(self):
        self.peek_service.stop()

    # ═══════════════════════════════════════════════════════════════
    # 主入口：偷看日记按钮
    # ═══════════════════════════════════════════════════════════════

    def handle_diary_button(self):
        if not self.user_id:
            logger.warning("[DiaryController] 未登录，无法查看日记")
            return
        if self._flow_active:
            logger.warning("[DiaryController] 流程进行中，忽略重复点击")
            return

        logger.info("[DiaryController] === 开始日记流程 ===")
        self._flow_active = True
        self._reset_state()

        self.animation_player.stop()
        self.stack.setCurrentIndex(0)
        self.diary_window_ready.emit(self.diary_window)

        # ★ 翻页动画 + DB 查询并行启动
        self.animation_player.play(ANIMATION_FLIP, loop=False)
        self._start_diary_query()

    # ═══════════════════════════════════════════════════════════════
    # 动画流程控制
    # ═══════════════════════════════════════════════════════════════

    def _on_animation_finished(self):
        """非循环动画完成 → 按模式分发"""
        mode = self._mode
        logger.info(f"[DiaryController] 动画完成, mode={mode}")

        if mode == "existing":
            QTimer.singleShot(0, self._show_existing_diary)
        elif mode == "generating":
            QTimer.singleShot(0, self._start_loop_and_generate)
        elif mode == "final_blank":
            QTimer.singleShot(0, self._show_generated_diary)
        elif mode is None:
            logger.info("[DiaryController] 动画播完但查询未完成，等待查询回调驱动")

    def _on_loop_cycle_done(self):
        """循环动画每轮检查点 — 检测生成是否完成"""
        if self._mode != "generating":
            return

        if self._generated_diary is not None:
            logger.info("[DiaryController] 生成完成，叫停循环 → 播放最终空白页")
            self._finalize_generation()
        elif self._generation_error is not None:
            logger.error(f"[DiaryController] 生成失败: {self._generation_error}")
            self.animation_player.stop()
            QTimer.singleShot(0, self._reset_and_close)

    # ═══════════════════════════════════════════════════════════════
    # 各阶段执行
    # ═══════════════════════════════════════════════════════════════

    def _start_loop_and_generate(self):
        self._start_generation_flow()
        self.animation_player.play(ANIMATION_BLANK, loop=True)

    def _show_existing_diary(self):
        if self._existing_diary:
            is_stale = bool(self._stale_info and self._stale_info.get("is_stale"))
            self._populate_notebook(self._existing_diary, is_stale=is_stale)
        self._switch_to_content()
        self._existing_diary = None
        self._flow_active = False

    def _show_generated_diary(self):
        if self._generated_diary:
            self._populate_notebook(self._generated_diary, is_stale=False)
            self._load_diary_dates()
            self._generated_diary = None
        self._switch_to_content()
        self._mode = None
        self._flow_active = False

    # ═══════════════════════════════════════════════════════════════
    # 日记生成（异步 QThread）
    # ═══════════════════════════════════════════════════════════════

    def _start_generation_flow(self):
        self._generated_diary = None
        self._generation_error = None
        self.generation_worker = DiaryGenerationWorker(
            diary_service=self.diary_service,
            character_key=self.character_key,
            user_id=self.user_id
        )
        self.generation_worker.generation_finished.connect(self._on_worker_finished)
        self.generation_worker.generation_error.connect(self._on_worker_error)
        self.generation_worker.start()

    def _on_worker_finished(self, diary):
        """生成完成 → 立即终止循环动画，不等下一轮检测"""
        self._generated_diary = diary
        self.generation_worker = None
        logger.info("[DiaryController] 日记生成完成，立即终止循环")
        if self._mode == "generating":
            self._finalize_generation()

    def _on_worker_error(self, error_msg):
        self._generation_error = error_msg
        self.generation_worker = None

    def _finalize_generation(self):
        """终止循环动画 → 播放最终空白页"""
        self.animation_player.stop()
        self._mode = "final_blank"
        QTimer.singleShot(0, lambda: self.animation_player.play(ANIMATION_BLANK, loop=False))

    # ═══════════════════════════════════════════════════════════════
    # 日记查询（异步 QThread）
    # ═══════════════════════════════════════════════════════════════

    def _start_diary_query(self):
        self.query_worker = DiaryQueryWorker(
            diary_service=self.diary_service,
            character_key=self.character_key,
            user_id=self.user_id
        )
        self.query_worker.query_finished.connect(self._on_query_result)
        self.query_worker.query_error.connect(self._on_query_error)
        self.query_worker.start()

    def _on_query_result(self, result):
        self.query_worker = None
        if result:
            diary = result.get("diary")
            self._existing_diary = diary
            self._stale_info = result.get("stale_info")
            self._mode = "existing"
            diary_date = diary.get("diary_date") if diary else None
            if diary_date:
                self._current_date = diary_date
            logger.info(f"[DiaryController] 后台查询：已有日记, date={diary_date}"
                  + (f", stale={self._stale_info}" if self._stale_info else ""))
        else:
            logger.info("[DiaryController] 后台查询：今日无日记，需生成")
            self._mode = "generating"
            self._current_date = date.today().strftime("%Y-%m-%d")

        self._load_diary_dates()

        if not self.animation_player.timer.isActive():
            QTimer.singleShot(0, self._on_animation_finished)

    def _on_query_error(self, error_msg):
        self.query_worker = None
        logger.error(f"[DiaryController] 后台查询失败: {error_msg}")
        self._generation_error = error_msg
        self._mode = "generating"
        if not self.animation_player.timer.isActive():
            QTimer.singleShot(0, self._on_animation_finished)

    # ═══════════════════════════════════════════════════════════════
    # 日期导航
    # ═══════════════════════════════════════════════════════════════

    def _load_diary_dates(self):
        self._run_async(
            lambda: self.diary_service.get_available_dates(
                character_key=self.character_key, user_id=self.user_id),
            self._dates_loaded
        )

    def _on_dates_loaded(self, dates):
        self._available_dates = dates
        logger.info(f"[DiaryController] 日期列表加载完成: {len(dates)} 天")
        if self._current_date:
            self._update_nav_state()

    def _navigate_date_offset(self, direction: int):
        """通用日期导航：direction = -1（前一天）或 +1（后一天）"""
        if not self._current_date or not self._available_dates:
            return
        dates = sorted(self._available_dates)
        try:
            idx = dates.index(self._current_date)
        except ValueError:
            return
        new_idx = idx + direction
        if new_idx < 0 or new_idx >= len(dates):
            return
        target_date = dates[new_idx]
        logger.info(f"[DiaryController] 日期导航: {self._current_date} → {target_date}")
        self._run_async(
            lambda: self.diary_service.query_diary(
                character_key=self.character_key, user_id=self.user_id, diary_date=target_date),
            self._navigate_result,
            target_date
        )

    def _on_navigate_result(self, date_str: str, result):
        if result and result.get("diary"):
            diary = result["diary"]
            self._current_date = date_str
            self._stale_info = result.get("stale_info")
            is_stale = bool(self._stale_info and self._stale_info.get("is_stale"))
            self._populate_notebook(diary, is_stale=is_stale)
            logger.info(f"[DiaryController] 日期导航完成: {date_str}")
        else:
            logger.info(f"[DiaryController] 日期 {date_str} 没有日记")

    # ═══════════════════════════════════════════════════════════════
    # 日记重新生成
    # ═══════════════════════════════════════════════════════════════

    def _handle_regenerate(self):
        if not self._current_date:
            return
        logger.info(f"[DiaryController] 请求重新生成日记: {self._current_date}")
        if self._flow_active:
            logger.warning("[DiaryController] 流程进行中，忽略重新生成")
            return
        self._flow_active = True

        self.notebook.clear_for_typing()
        self._switch_to_content()

        def _regenerate():
            try:
                diary = self.diary_service.generate_diary(
                    character_key=self.character_key, user_id=self.user_id,
                    diary_date=self._current_date
                )
                if diary:
                    self._regenerate_done.emit(diary)
                else:
                    self._regenerate_error.emit("该日期无活动记录")
            except Exception as e:
                self._regenerate_error.emit(str(e))

        self._regenerate_thread = Thread(target=_regenerate, daemon=True)
        self._regenerate_thread.start()

    def _on_regenerate_done(self, diary):
        content = diary.get("content", "")
        date_str = diary.get("diary_date", self._current_date or "")
        logger.info(f"[DiaryController] 重新生成完成，启动打字机效果 ({len(content)} 字)")

        self._load_diary_dates()
        if date_str:
            self._current_date = date_str
        self._update_nav_state()
        self.notebook.set_stale_hint(False)
        self._stale_info = None

        display_date = format_date_display(self._current_date) if self._current_date else ""
        self.notebook.start_typing(content, date_str=display_date)
        self._flow_active = False

    def _on_regenerate_error(self, error_msg):
        logger.error(f"[DiaryController] 重新生成失败: {error_msg}")
        self._generation_error = error_msg
        self._flow_active = False
        self._mode = None

    # ═══════════════════════════════════════════════════════════════
    # 内部工具方法
    # ═══════════════════════════════════════════════════════════════

    def _populate_notebook(self, diary: dict, is_stale: bool = False):
        """统一的日记内容填充：格式化日期 + 计算导航状态 + 设置 notebook"""
        date_str = format_date_display(self._current_date)
        has_prev, has_next = DiaryService.get_date_nav_availability(
            self._current_date, self._available_dates
        )
        self.notebook.set_diary(
            diary, date_str=date_str,
            has_prev=has_prev, has_next=has_next,
            show_stale=is_stale
        )

    def _update_nav_state(self):
        """仅更新导航按钮状态（不改变日记内容）"""
        has_prev, has_next = DiaryService.get_date_nav_availability(
            self._current_date, self._available_dates
        )
        self.notebook.set_date_nav_state(has_prev, has_next)

    def _switch_to_content(self):
        """切换到日记内容页并强制刷新"""
        self.stack.setCurrentIndex(1)
        self.stack.repaint()

    def _run_async(self, func, signal, *pre_args):
        """在后台线程执行 func()，完成后 emit signal(*pre_args, result)"""
        def _wrapper():
            try:
                result = func()
                signal.emit(*pre_args, result)
            except Exception as e:
                logger.error(f"[DiaryController] 后台任务异常: {e}")

        Thread(target=_wrapper, daemon=True).start()

    # ═══════════════════════════════════════════════════════════════
    # 清理
    # ═══════════════════════════════════════════════════════════════

    def _on_window_closed(self):
        logger.info("[DiaryController] 日记窗口关闭")
        self.animation_player.stop()
        self._cleanup_workers()
        self._reset_state()
        self.diary_window_close.emit()

    def _reset_and_close(self):
        self._reset_state()
        self.animation_player.stop()
        self._cleanup_workers()
        self.diary_window.close()

    def _reset_state(self):
        self._flow_active = False
        self._mode = None
        self._generated_diary = None
        self._generation_error = None
        self._existing_diary = None

    def _cleanup_workers(self):
        if self.query_worker and self.query_worker.isRunning():
            self.query_worker.quit()
            self.query_worker.wait(1000)
        self.query_worker = None
        if self.generation_worker and self.generation_worker.isRunning():
            self.generation_worker.quit()
            self.generation_worker.wait(1000)
        self.generation_worker = None
        self._regenerate_thread = None

    # ═══════════════════════════════════════════════════════════════
    # 用户 / 角色切换
    # ═══════════════════════════════════════════════════════════════

    def set_user(self, user_id):
        self.user_id = user_id
        self.peek_service.set_user(user_id)

    def set_character(self, character_key):
        self.character_key = character_key
