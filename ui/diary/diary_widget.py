"""
日记本双页展示组件 v7
- 底图使用 assets/diary/diary01~05.png 中随机一张
- 文字（日期、正文）渲染在底图上方
- 日期在左页顶部，内容行带淡色下划线
- 左右边缘为日期导航按钮（←前一天 / 后一天→）
- 当天日记过期时底部显示"重新生成"提示
"""
import random
from pathlib import Path
from PyQt5.QtWidgets import QWidget
from PyQt5.QtCore import Qt, QRectF, QPointF, QTimer, pyqtSignal
from PyQt5.QtGui import (
    QPainter, QFont, QColor, QPen, QFontMetrics, QCursor, QPixmap,
)

# ── 基础色 ──────────────────────────────────────────────
TEXT_BODY   = QColor("#3E2B18")
TEXT_DATE   = QColor("#6B4F30")
UNDERLINE   = QColor("#C8B898")

# ── 翻页按钮 ────────────────────────────────────────────
BTN_W = 32                          # 翻页按钮区域宽度
CLOSE_W = 32                        # 关闭按钮区域宽/高

# ── 可爱手写字体 ────────────────────────────────────────
_HW_FAMILY = ""

def _hw_family() -> str:
    global _HW_FAMILY
    if _HW_FAMILY:
        return _HW_FAMILY
    for name in ["华文楷体","Ma Shan Zheng", "ZCOOL KuaiLe", "FangSong",
                 "Microsoft YaHei", "SimSun"]:
        f = QFont(name, 20)
        fam = f.family()
        if fam == name or name.startswith(fam):
            _HW_FAMILY = name
            return name
    _HW_FAMILY = "Microsoft YaHei"
    return _HW_FAMILY

# ── 底图文件名 ──────────────────────────────────────────
BG_FILES = ["diary01.png", "diary02.png", "diary03.png", "diary04.png", "diary05.png"]


# ═══════════════════════════════════════════════════════════════
class DiaryNotebookWidget(QWidget):
    """日记本双页展示组件 v7。

    输入: set_diary(data, date_str, has_prev, has_next, show_stale)
    日期导航: 左边缘 < 前一天 / 右边缘 > 后一天
    重新生成: 底部过期提示 + 按钮
    拖动: 按钮之外的区域按住即可拖动窗口
    """

    # ── 信号 ──
    date_nav_prev = pyqtSignal()       # 用户点击左箭头 → 前一天
    date_nav_next = pyqtSignal()       # 用户点击右箭头 → 后一天
    regenerate_requested = pyqtSignal() # 用户点击重新生成

    COVER_MARGIN   = 12
    SPINE_RATIO    = 0.028
    TEXT_MARGIN    = 0.10
    LINE_SPACING   = 2
    PAGE_BOTTOM_RATIO = 0.80   # 日记图片中书签以下，文字截止

    def __init__(self, parent=None):
        super().__init__(parent)
        self._diary_data: dict = {}
        self._all_pages: list[list[str]] = []
        self._spread = 0
        self._hover_left = False
        self._hover_right = False
        self._hover_close = False
        self._hover_regenerate = False

        # ── 日期导航状态（由控制器设置） ──
        self._display_date = ""       # 顶部显示的日期字符串（如"2026年6月3日"）
        self._has_prev_date = False   # 是否有前一天日记
        self._has_next_date = False   # 是否有后一天日记

        # ── 过期提示状态 ──
        self._show_stale_hint = False
        self._regenerate_hint = "今天还有更多活动哦，要不要重新生成看看？"

        self._bg_images: list[QPixmap] = []
        self._current_bg: QPixmap | None = None
        self._load_assets()

        self.setMouseTracking(True)
        self.setMinimumSize(500, 360)

        # ── 透明背景 ──────────────────────────────
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setStyleSheet("background: transparent;")

        # ── 拖动相关 ──────────────────────────────
        self._drag_pos = None
        self._drag_win_pos = None

    # ═══════════════════════════════════════════════════════════
    # 素材加载
    # ═══════════════════════════════════════════════════════════
    def _asset_dir(self) -> Path:
        return Path(__file__).resolve().parent.parent.parent / "assets" / "diary"

    def _load_assets(self):
        ad = self._asset_dir()
        for fname in BG_FILES:
            path = ad / fname
            if path.exists():
                self._bg_images.append(QPixmap(str(path)))
        if self._bg_images:
            self._current_bg = random.choice(self._bg_images)

    # ═══════════════════════════════════════════════════════════
    # 底图切换
    # ═══════════════════════════════════════════════════════════
    def _switch_bg(self):
        if len(self._bg_images) <= 1:
            return
        others = [img for img in self._bg_images if img is not self._current_bg]
        self._current_bg = random.choice(others)

    # ═══════════════════════════════════════════════════════════
    # 公共接口
    # ═══════════════════════════════════════════════════════════
    def set_diary(self, data: dict, date_str: str = "",
                  has_prev: bool = False, has_next: bool = False,
                  show_stale: bool = False):
        """设置日记内容和导航状态"""
        self._diary_data = data
        self._display_date = date_str
        self._has_prev_date = has_prev
        self._has_next_date = has_next
        self._show_stale_hint = show_stale
        self._spread = 0
        if self._bg_images:
            self._current_bg = random.choice(self._bg_images)
        self._recalc()
        self.update()

    def set_date_nav_state(self, has_prev: bool, has_next: bool, date_str: str = ""):
        """更新日期导航状态（不改变日记内容）"""
        self._has_prev_date = has_prev
        self._has_next_date = has_next
        if date_str:
            self._display_date = date_str
        self.update()

    def set_stale_hint(self, show: bool):
        """显示/隐藏过期提示"""
        self._show_stale_hint = show
        self.update()

    # ═══════════════════════════════════════════════════════════
    # 打字机效果（重新生成时使用）
    # ═══════════════════════════════════════════════════════════
    def clear_for_typing(self):
        """清空日记内容，准备打字机效果"""
        self._diary_data = {"date": "", "content": ""}
        self._all_pages = []
        self._spread = 0
        self.update()

    def start_typing(self, full_text: str, date_str: str = ""):
        """
        启动打字机效果：逐段填充日记内容

        每 30ms 输出约 3-5 个字符，内容自动折行分页。
        文字先填满左页 → 右页 → 自动翻到新跨页。
        """
        self._diary_data = {"date": date_str, "content": ""}
        self._typing_full = full_text
        self._typing_pos = 0
        self._spread = 0

        # 清除旧 timer
        if hasattr(self, '_typing_timer') and self._typing_timer:
            self._typing_timer.stop()

        self._typing_timer = QTimer()
        self._typing_timer.timeout.connect(self._typing_step)
        self._typing_timer.start(25)  # 25ms 间隔

    def _typing_step(self):
        """打字机每步：追加一小段文字"""
        if self._typing_pos >= len(self._typing_full):
            self._typing_timer.stop()
            return

        # 每次追加 2-6 个字符（模拟打字速度波动）
        import random
        chunk_size = random.randint(2, 6)
        end = min(self._typing_pos + chunk_size, len(self._typing_full))
        self._typing_pos = end

        self._diary_data["content"] = self._typing_full[:self._typing_pos]
        self._recalc()

        # 自动翻到最后一跨页（最新内容所在页）
        total = self._total_spreads()
        if total > 1:
            self._spread = total - 1

        self.update()

    def _date_str(self) -> str:
        d = self._diary_data
        if d.get("date"):
            return d["date"]
        ct = d.get("create_time", "")
        if ct:
            return ct[:10].replace("-", "年", 1).replace("-", "月", 1) + "日"
        return ""

    def _content(self) -> str:
        return self._diary_data.get("content", "")

    # ═══════════════════════════════════════════════════════════
    # 坐标
    # ═══════════════════════════════════════════════════════════
    def _spine_w(self) -> int:
        return max(int(self.width() * self.SPINE_RATIO), 6)

    def _page_dims(self):
        cm = self.COVER_MARGIN
        sw = self._spine_w()
        pw = (self.width() - cm * 2 - sw) // 2
        ph = int(self.height() * self.PAGE_BOTTOM_RATIO) - cm * 2
        return max(pw, 10), max(ph, 10)

    def _left_rect(self) -> QRectF:
        cm = self.COVER_MARGIN
        pw, ph = self._page_dims()
        return QRectF(cm, cm, pw, ph)

    def _right_rect(self) -> QRectF:
        cm = self.COVER_MARGIN
        pw, ph = self._page_dims()
        sw = self._spine_w()
        return QRectF(cm + pw + sw, cm, pw, ph)

    def _text_rect(self) -> QRectF:
        pw, ph = self._page_dims()
        tm = int(pw * self.TEXT_MARGIN)
        return QRectF(tm, tm, pw - tm * 2, ph - tm * 2)

    # ═══════════════════════════════════════════════════════════
    # 分页
    # ═══════════════════════════════════════════════════════════
    def _recalc(self):
        content = self._content()
        if not content:
            self._all_pages = []
            return
        tr = self._text_rect()
        fm = QFontMetrics(self._body_font())
        line_h = int(fm.height() * self.LINE_SPACING)
        max_lines = max(1, int(tr.height() // line_h))

        all_lines = self._wrap(content, tr.width(), fm)  # list of (text, is_para_start)
        pages = []
        for i in range(0, len(all_lines), max_lines):
            pages.append(all_lines[i:i + max_lines])
        self._all_pages = pages

    def _left_lines(self):
        i = self._spread * 2
        return self._all_pages[i] if i < len(self._all_pages) else []

    def _right_lines(self):
        i = self._spread * 2 + 1
        return self._all_pages[i] if i < len(self._all_pages) else []

    def _total_spreads(self):
        return (len(self._all_pages) + 1) // 2 if self._all_pages else 0

    def _can_prev(self):
        """左箭头是否可用：同日记内还有前一跨页，或有前一天日记"""
        return self._spread > 0 or self._has_prev_date

    def _can_next(self):
        """右箭头是否可用：同日记内还有后一跨页，或有后一天日记"""
        return self._spread < self._total_spreads() - 1 or self._has_next_date

    # ═══════════════════════════════════════════════════════════
    # 字体
    # ═══════════════════════════════════════════════════════════
    def _font_size(self) -> int:
        pw, _ = self._page_dims()
        return max(7, min(18, pw // 22 - 2))

    def _body_font(self) -> QFont:
        return QFont(_hw_family(), self._font_size())

    def _date_font(self) -> QFont:
        f = QFont(_hw_family(), self._font_size() + 2)
        f.setBold(True)
        return f

    # ═══════════════════════════════════════════════════════════
    # 折行
    # ═══════════════════════════════════════════════════════════
    def _wrap(self, text: str, max_w: int, fm: QFontMetrics) -> list[tuple[str, bool]]:
        """折行，返回 [(line_text, is_paragraph_start), ...]，不含空行"""
        result: list[tuple[str, bool]] = []
        cur = ""
        indent_w = fm.horizontalAdvance("测") * 2   # 段首缩进 2 字符
        next_is_para = True  # 文本开头视为新段落
        for ch in text:
            if ch == "\n":
                if cur:
                    result.append((cur, next_is_para))
                    cur = ""
                next_is_para = True  # 换行后的下一段文字是新段落
                continue
            # 段首行用缩进后的宽度折行，续行用完整宽度
            line_w = max_w - indent_w if next_is_para else max_w
            trial = cur + ch
            if fm.horizontalAdvance(trial) > line_w and cur:
                result.append((cur, next_is_para))
                cur = ch
                next_is_para = False  # 自动折行不算新段落
            else:
                cur = trial
        if cur:
            result.append((cur, next_is_para))
        return result

    # ═══════════════════════════════════════════════════════════
    # resize
    # ═══════════════════════════════════════════════════════════
    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self._diary_data:
            self._recalc()
            total = self._total_spreads()
            if total > 0 and self._spread >= total:
                self._spread = total - 1

    # ═══════════════════════════════════════════════════════════
    # 鼠标交互：按钮翻页 + 其余区域拖动
    # ═══════════════════════════════════════════════════════════
    def mousePressEvent(self, event):
        if event.button() != Qt.LeftButton:
            return

        x = event.pos().x()
        y = event.pos().y()

        # 右上角关闭按钮
        if x > self.width() - CLOSE_W and y < CLOSE_W:
            self.window().close()
            return

        # 底部重新生成按钮
        if self._show_stale_hint and self._hover_regenerate:
            self.regenerate_requested.emit()
            return

        # 左边缘按钮 → 前一天
        if x < BTN_W:
            self._do_flip(-1)
            return

        # 右边缘按钮 → 后一天
        if x > self.width() - BTN_W:
            self._do_flip(1)
            return

        # 其他位置 → 开始拖动窗口
        self._drag_pos = event.globalPos()
        self._drag_win_pos = self.window().pos()

    def mouseMoveEvent(self, event):
        # 拖动窗口
        if self._drag_pos is not None and event.buttons() == Qt.LeftButton:
            delta = event.globalPos() - self._drag_pos
            self.window().move(self._drag_win_pos + delta)
            return

        # 按钮悬停检测
        x = event.pos().x()
        y = event.pos().y()
        old_left = self._hover_left
        old_right = self._hover_right
        old_close = self._hover_close
        old_regenerate = self._hover_regenerate

        self._hover_left = (x < BTN_W)
        self._hover_right = (x > self.width() - BTN_W)
        self._hover_close = (x > self.width() - CLOSE_W and y < CLOSE_W)
        self._hover_regenerate = self._check_regenerate_hit(x, y)

        if (self._hover_left != old_left or self._hover_right != old_right
                or self._hover_close != old_close
                or self._hover_regenerate != old_regenerate):
            self.update()
            if (self._hover_left or self._hover_right
                    or self._hover_close or self._hover_regenerate):
                self.setCursor(QCursor(Qt.PointingHandCursor))
            else:
                self.setCursor(QCursor(Qt.ArrowCursor))

    def mouseReleaseEvent(self, event):
        self._drag_pos = None
        self._drag_win_pos = None

    def leaveEvent(self, event):
        if self._hover_left or self._hover_right or self._hover_close or self._hover_regenerate:
            self._hover_left = False
            self._hover_right = False
            self._hover_close = False
            self._hover_regenerate = False
            self.setCursor(QCursor(Qt.ArrowCursor))
            self.update()

    def _check_regenerate_hit(self, x: int, y: int) -> bool:
        """检测是否点击在重新生成按钮区域（与 _draw_stale_hint 坐标一致）"""
        if not self._show_stale_hint:
            return False

        hint_y = self.height() - 36
        if y < hint_y - 4 or y > hint_y + 26:
            return False

        # 用与 _draw_stale_hint 相同的计算方式
        hint_text = self._regenerate_hint
        fm = QFontMetrics(QFont(_hw_family(), 10))
        text_w = fm.horizontalAdvance(hint_text)
        btn_w = fm.horizontalAdvance("🔄 重新生成") + 12
        total_w = text_w + btn_w
        start_x = (self.width() - total_w) // 2

        # 按钮区域与 _draw_stale_hint 中的 btn_rect 一致
        btn_x = start_x + text_w - 4
        btn_rect_w = btn_w + 8
        return btn_x <= x <= btn_x + btn_rect_w

    # ═══════════════════════════════════════════════════════════
    # 翻页逻辑：同日记内跨页优先 → 边界处触发日期导航
    # ═══════════════════════════════════════════════════════════
    def _do_flip(self, direction: int):
        """
        翻页，direction: -1=上一页, 1=下一页
        - 同日记内有更多跨页 → 切换 _spread
        - 已到边界 → 发射信号请求加载前一天/后一天日记
        """
        if direction == -1:
            if self._spread > 0:
                self._spread -= 1
                self._switch_bg()
                self.update()
            else:
                self.date_nav_prev.emit()
        else:
            total = self._total_spreads()
            if self._spread < total - 1:
                self._spread += 1
                self._switch_bg()
                self.update()
            else:
                self.date_nav_next.emit()

    # ═══════════════════════════════════════════════════════════
    # 主绘制
    # ═══════════════════════════════════════════════════════════
    def paintEvent(self, event):
        qp = QPainter(self)
        qp.setRenderHint(QPainter.Antialiasing)
        qp.setRenderHint(QPainter.TextAntialiasing)

        self._draw_bg(qp)
        self._draw_left_text(qp)
        self._draw_right_text(qp)
        self._draw_nav(qp)
        if self._show_stale_hint:
            self._draw_stale_hint(qp)

    def _draw_bg(self, qp: QPainter):
        if self._current_bg and not self._current_bg.isNull():
            scaled = self._current_bg.scaled(
                self.size(), Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
            qp.drawPixmap(0, 0, scaled)

    # ═══════════════════════════════════════════════════════════
    # 文字
    # ═══════════════════════════════════════════════════════════
    def _draw_left_text(self, qp: QPainter):
        """左页：日期（顶部）+ 下划线 + 正文"""
        r = self._left_rect()
        tr = self._text_rect()
        dx = r.x() + tr.x()
        dy = r.y() + tr.y()
        ty = dy  # 正文起始 y，默认从顶部开始

        date_str = self._date_str()
        if date_str:
            df = self._date_font()
            dfm = QFontMetrics(df)
            qp.save()
            qp.setFont(df)
            qp.setPen(TEXT_DATE)
            qp.drawText(QRectF(dx, dy, tr.width(), dfm.height()),
                        Qt.AlignLeft, date_str)
            qp.restore()

            # 日期下划线
            ly = dy + dfm.height() + 3
            qp.save()
            qp.setPen(QPen(UNDERLINE, 1))
            qp.drawLine(QPointF(dx, ly), QPointF(dx + tr.width(), ly))
            qp.restore()

            ty = ly + 10

        lines = self._left_lines()
        # 正文可用高度 = 文本区高度 - 日期占用的顶部空间
        text_h = tr.height() - (ty - dy)
        self._draw_text_block(qp, lines, dx, ty, tr.width(), text_h)

    def _draw_right_text(self, qp: QPainter):
        """右页：正文（从顶部开始，无日期），整体左移一个字符"""
        r = self._right_rect()
        tr = self._text_rect()
        fm = QFontMetrics(self._body_font())
        char_w = fm.horizontalAdvance("测")
        dx = r.x() + tr.x() - char_w
        dy = r.y() + tr.y()

        lines = self._right_lines()
        self._draw_text_block(qp, lines, dx, dy, tr.width(), tr.height())

    def _draw_text_block(self, qp: QPainter, lines: list[tuple[str, bool]],
                         ox: float, oy: float, max_w: float, max_h: float):
        font = self._body_font()
        fm = QFontMetrics(font)
        line_h = int(fm.height() * self.LINE_SPACING)
        indent_w = fm.horizontalAdvance("测") * 2       # 段首缩进 2 字符
        para_gap = max(1, int(line_h * 0.25))           # 段前段后 0.25 行

        qp.save()
        qp.setFont(font)
        cur_y = oy
        for idx, (text, is_para) in enumerate(lines):
            # 段前间距
            if is_para and idx > 0:
                cur_y += para_gap
            # 文本 x 坐标（段首缩进）
            lx = ox + (indent_w if is_para else 0)
            # 正文
            qp.setPen(TEXT_BODY)
            ly = cur_y + fm.ascent()
            qp.drawText(QPointF(lx, ly), text)
            # 淡色下划线（紧贴文字下方）
            uly = cur_y + fm.height() + 2
            qp.setPen(QPen(UNDERLINE, 1))
            qp.drawLine(QPointF(ox, uly), QPointF(ox + max_w, uly))
            cur_y += line_h
            # 段后间距
            if is_para and idx < len(lines) - 1:
                cur_y += para_gap
        qp.restore()

    # ═══════════════════════════════════════════════════════════
    # 日期导航按钮 / 日期标签 / 关闭按钮
    # ═══════════════════════════════════════════════════════════
    def _draw_nav(self, qp: QPainter):
        # 左翻页按钮
        if self._can_prev():
            self._draw_btn(qp, "left", self._hover_left)
        # 右翻页按钮
        if self._can_next():
            self._draw_btn(qp, "right", self._hover_right)
        # 右上角关闭按钮
        self._draw_close_btn(qp)

    def _draw_btn(self, qp: QPainter, side: str, hover: bool):
        """绘制半透明翻页按钮 < 或 >"""
        if side == "left":
            rect = QRectF(0, 0, BTN_W, self.height())
            arrow = "<"
        else:
            rect = QRectF(self.width() - BTN_W, 0, BTN_W, self.height())
            arrow = ">"

        # hover 时高亮，平时淡淡可见
        alpha = 210 if hover else 110
        c = QColor(150, 140, 130, alpha)
        qp.save()
        qp.setPen(QPen(c, 2))
        qp.setFont(QFont("Microsoft YaHei", 18, QFont.Bold))
        qp.drawText(rect, Qt.AlignCenter, arrow)
        qp.restore()

    def _draw_close_btn(self, qp: QPainter):
        """绘制右上角关闭按钮 ×，hover 时才可见"""
        rect = QRectF(self.width() - CLOSE_W, 0, CLOSE_W, CLOSE_W)
        alpha = 200 if self._hover_close else 0
        c = QColor(150, 120, 110, alpha)
        qp.save()
        qp.setPen(QPen(c, 2))
        qp.setFont(QFont("Microsoft YaHei", 18, QFont.Bold))
        qp.drawText(rect, Qt.AlignCenter, "×")
        qp.restore()

    def _draw_stale_hint(self, qp: QPainter):
        """底部过期提示 + 重新生成按钮"""
        hint_y = self.height() - 36
        hint_w = self.width()

        qp.save()

        # 提示文字（居中，淡淡显示）
        hint_font = QFont(_hw_family(), 10)
        qp.setFont(hint_font)
        qp.setPen(QColor(160, 130, 100, 180))

        hint_text = self._regenerate_hint
        fm = QFontMetrics(hint_font)
        text_w = fm.horizontalAdvance(hint_text)

        # "重新生成" 按钮文字宽度
        btn_text = "🔄 重新生成"
        btn_w = fm.horizontalAdvance(btn_text) + 12

        total_w = text_w + btn_w
        start_x = (hint_w - total_w) // 2

        # 绘制提示文字
        qp.drawText(QRectF(start_x, hint_y, text_w, 22), Qt.AlignLeft | Qt.AlignVCenter, hint_text)

        # 绘制重新生成按钮（hover 时高亮）
        btn_x = start_x + text_w
        btn_rect = QRectF(btn_x - 4, hint_y - 2, btn_w + 8, 24)

        if self._hover_regenerate:
            btn_color = QColor(180, 120, 80, 220)
            qp.setPen(QPen(QColor(180, 120, 80, 80), 1))
            qp.setBrush(QColor(255, 245, 230, 60))
            qp.drawRoundedRect(btn_rect, 6, 6)
        else:
            btn_color = QColor(150, 110, 80, 180)

        qp.setPen(btn_color)
        qp.setBrush(Qt.NoBrush)
        qp.drawText(QRectF(btn_x, hint_y, btn_w, 22), Qt.AlignLeft | Qt.AlignVCenter, btn_text)

        qp.restore()


if __name__ == "__main__":
    import sys
    from PyQt5.QtWidgets import QApplication, QVBoxLayout

    app = QApplication(sys.argv)

    # ── 透明无边框窗口 ──────────────────────────
    window = QWidget()
    window.setWindowTitle("日记本测试")
    window.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
    window.setAttribute(Qt.WA_TranslucentBackground)
    window.setStyleSheet("background: transparent;")
    window.resize(800, 600)
    window.setMinimumSize(400, 300)

    layout = QVBoxLayout(window)
    layout.setContentsMargins(0, 0, 0, 0)

    diary = DiaryNotebookWidget()
    layout.addWidget(diary)

    test_data = {
        "date": "2025年5月27日",
        "content": (
            "今天天气很好，窗外的阳光洒进房间，暖暖的。\n\n"
            "上午用VS Code写了好几个小时的代码，把那个拖了很久的bug终于修掉了。"
            "修bug的过程很折磨，但修完后的成就感真的很棒。\n\n"
            "中午煮了一碗拉面，配了个溏心蛋，简单又满足。"
            "下午继续工作，看了几篇技术文章，学到了不少新东西。\n\n"
            "傍晚出门散了个步，路过花店买了束小雏菊放在桌上。"
            "晚上看了两集新番，剧情越来越精彩了，期待下一集。\n\n"
            "明天也要继续努力呀！加油加油～"
        ),
    }
    diary.set_diary(test_data)

    window.show()
    sys.exit(app.exec_())
