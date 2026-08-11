"""تقویم شمسی مینیمال برای داشبورد — الهام از تقویم ماهانهٔ فارسی.

قابلیت‌های قبلی حفظ شده:
- نشانه‌گذاری سررسید چک صادره (قرمز) / دریافتی (آبی) / هر دو (بنفش)
- Tooltip جزئیات چک
- هماهنگ با تم روشن و تیره
"""

import jdatetime
from PyQt6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QGridLayout,
    QFrame,
    QLabel,
    QSizePolicy,
)
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QFont, QCursor
from qfluentwidgets import (
    CaptionLabel,
    StrongBodyLabel,
    BodyLabel,
    setFont,
    isDarkTheme,
    PushButton,
)

from services.cheque_service import ChequeService

# شنبه = ۰ … جمعه = ۶  (مطابق jdatetime.weekday که شنبه=6 در استاندارد پایتون؟)
# jdatetime: Monday=0 ... Sunday=6 مثل datetime
# در ایران هفته از شنبه شروع می‌شود:
# شنبه=5 در weekday() پایتون؟  datetime: Mon=0 ... Sun=6
# jdatetime.date.weekday() same as datetime: Mon=0 ... Sun=6
# شنبه = 5, یکشنبه = 6, دوشنبه = 0, ...
WEEKDAY_NAMES = ["شنبه", "یکشنبه", "دوشنبه", "سه‌شنبه", "چهارشنبه", "پنجشنبه", "جمعه"]
MONTH_NAMES = [
    "",
    "فروردین",
    "اردیبهشت",
    "خرداد",
    "تیر",
    "مرداد",
    "شهریور",
    "مهر",
    "آبان",
    "آذر",
    "دی",
    "بهمن",
    "اسفند",
]


def _jalali_week_index(jdate: jdatetime.date) -> int:
    """ایندکس ستون: شنبه=0 … جمعه=6.

    توجه: jdatetime.date.weekday() در بعضی نسخه‌ها با روز واقعی میلادی
    هم‌خوان نیست (مثلاً ۱۵ مرداد ۱۴۰۵ را شنبه برمی‌گرداند در حالی که
    پنجشنبه است). برای اطمینان از weekday تقویم میلادیِ معادل استفاده می‌کنیم.
    """
    # Python/Gregorian: Mon=0 ... Sun=6
    # ایرانی: Sat=0, Sun=1, Mon=2, Tue=3, Wed=4, Thu=5, Fri=6
    wd = jdate.togregorian().weekday()
    return (wd + 2) % 7


def _theme_colors():
    dark = isDarkTheme()
    if dark:
        return {
            "card_bg": "rgba(255,255,255,0.04)",
            "card_border": "rgba(255,255,255,0.08)",
            "header_bg": "#c2185b",
            "header_text": "#ffffff",
            "weekday_bg": "rgba(194,24,91,0.35)",
            "weekday_text": "#f8bbd0",
            "day_text": "#eaeaea",
            "muted_text": "rgba(255,255,255,0.28)",
            "today_bg": "rgba(194,24,91,0.28)",
            "today_text": "#ffffff",
            "hover_bg": "rgba(255,255,255,0.06)",
            "friday": "#ef9a9a",
            "legend": "rgba(255,255,255,0.55)",
            "dot_issued": "#ef5350",
            "dot_received": "#42a5f5",
            "dot_both": "#ab47bc",
        }
    return {
        "card_bg": "#ffffff",
        "card_border": "rgba(0,0,0,0.08)",
        "header_bg": "#d81b60",
        "header_text": "#ffffff",
        "weekday_bg": "#f8bbd0",
        "weekday_text": "#880e4f",
        "day_text": "#212121",
        "muted_text": "rgba(0,0,0,0.28)",
        "today_bg": "#fce4ec",
        "today_text": "#ad1457",
        "hover_bg": "rgba(0,0,0,0.04)",
        "friday": "#c62828",
        "legend": "rgba(0,0,0,0.50)",
        "dot_issued": "#e53935",
        "dot_received": "#1e88e5",
        "dot_both": "#8e24aa",
    }


class DayCell(QFrame):
    """یک خانهٔ روز در شبکهٔ ماهانه."""

    clicked = pyqtSignal(object)  # jdatetime.date

    def __init__(self, jdate, is_current_month, is_today, cheques, colors, parent=None):
        super().__init__(parent)
        self.jdate = jdate
        self.cheques = cheques or []
        self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.setMinimumSize(36, 40)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setFrameShape(QFrame.Shape.NoFrame)

        has_issued = any(c.get("direction") == "issued" for c in self.cheques)
        has_received = any(c.get("direction") == "received" for c in self.cheques)

        if has_issued and has_received:
            dot = colors["dot_both"]
        elif has_issued:
            dot = colors["dot_issued"]
        elif has_received:
            dot = colors["dot_received"]
        else:
            dot = None

        is_friday = _jalali_week_index(jdate) == 6
        if not is_current_month:
            text_color = colors["muted_text"]
            bg = "transparent"
        elif is_today:
            text_color = colors["today_text"]
            bg = colors["today_bg"]
        elif is_friday:
            text_color = colors["friday"]
            bg = "transparent"
        else:
            text_color = colors["day_text"]
            bg = "transparent"

        weight = "700" if is_today else "500"
        radius = "8px"
        self.setStyleSheet(
            f"""
            DayCell {{
                background-color: {bg};
                border-radius: {radius};
                border: none;
            }}
            DayCell:hover {{
                background-color: {colors["hover_bg"]};
            }}
            QLabel {{
                border: none;
                background: transparent;
                color: {text_color};
                font-weight: {weight};
            }}
            """
        )

        layout = QVBoxLayout(self)
        layout.setContentsMargins(2, 4, 2, 4)
        layout.setSpacing(2)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        day_label = QLabel(str(jdate.day))
        setFont(day_label, 12, QFont.Weight.Bold if is_today else QFont.Weight.Medium)
        day_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(day_label)

        # نقطهٔ کوچک برای چک
        dot_row = QHBoxLayout()
        dot_row.setSpacing(3)
        dot_row.setContentsMargins(0, 0, 0, 0)
        dot_row.setAlignment(Qt.AlignmentFlag.AlignCenter)
        if dot:
            mark = QLabel("●")
            mark.setStyleSheet(f"color: {dot}; font-size: 8px; border: none;")
            mark.setAlignment(Qt.AlignmentFlag.AlignCenter)
            dot_row.addWidget(mark)
        else:
            spacer = QLabel(" ")
            spacer.setFixedHeight(10)
            spacer.setStyleSheet("border: none; background: transparent;")
            dot_row.addWidget(spacer)
        layout.addLayout(dot_row)

        if self.cheques:
            tip_lines = [
                f"{'صادره' if c.get('direction') == 'issued' else 'دریافتی'} — "
                f"{c.get('person_name', '')} — {c.get('amount', 0):,} تومان"
                for c in self.cheques
            ]
            self.setToolTip("\n".join(tip_lines))

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self.jdate)
        super().mousePressEvent(event)


class JalaliCalendarWidget(QWidget):
    """تقویم ماهانهٔ شمسی مینیمال با ناوبری ماه و نشانه‌گذاری چک."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.setObjectName("jalaliCalendar")

        today = jdatetime.date.today()
        self.view_year = today.year
        self.view_month = today.month

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(8)

        # کارت اصلی
        self.card = QFrame()
        self.card.setObjectName("calendarCard")
        card_layout = QVBoxLayout(self.card)
        card_layout.setContentsMargins(0, 0, 0, 10)
        card_layout.setSpacing(0)

        # ---- هدر ماه ----
        self.header = QFrame()
        self.header.setObjectName("calendarHeader")
        self.header.setFixedHeight(48)
        header_layout = QHBoxLayout(self.header)
        header_layout.setContentsMargins(10, 4, 10, 4)
        header_layout.setSpacing(6)

        # در RTL: دکمهٔ راست = ماه قبل، چپ = ماه بعد
        self.btn_prev = PushButton("‹")
        self.btn_prev.setFixedSize(36, 32)
        self.btn_prev.setToolTip("ماه قبل")
        self.btn_prev.clicked.connect(self._prev_month)
        self.btn_next = PushButton("›")
        self.btn_next.setFixedSize(36, 32)
        self.btn_next.setToolTip("ماه بعد")
        self.btn_next.clicked.connect(self._next_month)

        self.month_title = StrongBodyLabel("")
        setFont(self.month_title, 14, QFont.Weight.Bold)
        self.month_title.setAlignment(Qt.AlignmentFlag.AlignCenter)

        header_layout.addWidget(self.btn_prev)
        header_layout.addStretch(1)
        header_layout.addWidget(self.month_title)
        header_layout.addStretch(1)
        header_layout.addWidget(self.btn_next)

        card_layout.addWidget(self.header)

        # ---- نام روزهای هفته ----
        self.weekday_bar = QFrame()
        self.weekday_bar.setObjectName("weekdayBar")
        self.weekday_bar.setFixedHeight(30)
        wd_layout = QHBoxLayout(self.weekday_bar)
        wd_layout.setContentsMargins(6, 0, 6, 0)
        wd_layout.setSpacing(0)
        self.weekday_labels = []
        for name in WEEKDAY_NAMES:
            lab = CaptionLabel(name)
            setFont(lab, 10, QFont.Weight.Medium)
            lab.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lab.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
            wd_layout.addWidget(lab)
            self.weekday_labels.append(lab)
        card_layout.addWidget(self.weekday_bar)

        # ---- شبکه روزها ----
        self.grid_host = QWidget()
        self.grid = QGridLayout(self.grid_host)
        self.grid.setContentsMargins(6, 6, 6, 4)
        self.grid.setSpacing(3)
        self.grid.setHorizontalSpacing(3)
        self.grid.setVerticalSpacing(3)
        card_layout.addWidget(self.grid_host)

        # ---- راهنما ----
        self.legend = CaptionLabel("● صادره   ● دریافتی   ● هر دو")
        setFont(self.legend, 9)
        self.legend.setAlignment(Qt.AlignmentFlag.AlignCenter)
        card_layout.addWidget(self.legend)

        root.addWidget(self.card)

        self._apply_theme_styles()
        self.load_data()

    # ------------------------------------------------------------------
    def _apply_theme_styles(self):
        c = _theme_colors()
        self.card.setStyleSheet(
            f"""
            #calendarCard {{
                background-color: {c["card_bg"]};
                border: 1px solid {c["card_border"]};
                border-radius: 12px;
            }}
            """
        )
        self.header.setStyleSheet(
            f"""
            #calendarHeader {{
                background-color: {c["header_bg"]};
                border-top-left-radius: 12px;
                border-top-right-radius: 12px;
                border-bottom-left-radius: 0px;
                border-bottom-right-radius: 0px;
            }}
            """
        )
        self.month_title.setStyleSheet(f"color: {c['header_text']}; background: transparent;")
        self.btn_prev.setStyleSheet(f"color: {c['header_text']};")
        self.btn_next.setStyleSheet(f"color: {c['header_text']};")
        self.weekday_bar.setStyleSheet(
            f"""
            #weekdayBar {{
                background-color: {c["weekday_bg"]};
                border: none;
            }}
            """
        )
        for lab in self.weekday_labels:
            lab.setStyleSheet(f"color: {c['weekday_text']}; background: transparent;")
        # legend با رنگ نقطه‌ها
        self.legend.setText(
            f'<span style="color:{c["dot_issued"]}">●</span> صادره &nbsp;&nbsp;'
            f'<span style="color:{c["dot_received"]}">●</span> دریافتی &nbsp;&nbsp;'
            f'<span style="color:{c["dot_both"]}">●</span> هر دو'
        )
        self.legend.setStyleSheet(f"color: {c['legend']}; background: transparent;")

    def _prev_month(self):
        if self.view_month == 1:
            self.view_month = 12
            self.view_year -= 1
        else:
            self.view_month -= 1
        self.load_data()

    def _next_month(self):
        if self.view_month == 12:
            self.view_month = 1
            self.view_year += 1
        else:
            self.view_month += 1
        self.load_data()

    def load_data(self):
        """بازسازی شبکهٔ ماه جاریِ نما + چک‌های سررسید."""
        self._apply_theme_styles()
        colors = _theme_colors()

        while self.grid.count():
            item = self.grid.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()

        year, month = self.view_year, self.view_month
        self.month_title.setText(f"{MONTH_NAMES[month]} {year}")

        first = jdatetime.date(year, month, 1)
        # تعداد روز ماه شمسی
        if month <= 6:
            days_in_month = 31
        elif month <= 11:
            days_in_month = 30
        else:
            try:
                jdatetime.date(year, 12, 30)
                days_in_month = 30
            except ValueError:
                days_in_month = 29

        start_col = _jalali_week_index(first)

        # چک‌ها برای کل ماه (+ حاشیه)
        start_range = first - jdatetime.timedelta(days=start_col)
        end_range = jdatetime.date(year, month, days_in_month) + jdatetime.timedelta(days=14)
        span_days = (end_range - start_range).days + 1
        upcoming = ChequeService.get_upcoming(days=max(60, span_days + 5))
        # get_upcoming فقط از امروز به جلو است — برای ماه‌های گذشته/کامل، مستقیم از DB هم می‌خوانیم
        all_cheques = self._cheques_between(
            start_range.strftime("%Y/%m/%d"),
            end_range.strftime("%Y/%m/%d"),
        )

        today = jdatetime.date.today()
        # شروع نمایش: ممکن است از ماه قبل باشد
        cursor = start_range
        cells = []
        # ۶ ردیف × ۷ ستون
        for i in range(42):
            key = cursor.strftime("%Y/%m/%d")
            day_cheques = all_cheques.get(key, [])
            is_cur = cursor.month == month and cursor.year == year
            is_today = cursor == today
            cell = DayCell(cursor, is_cur, is_today, day_cheques, colors)
            row, col = divmod(i, 7)
            self.grid.addWidget(cell, row, col)
            cells.append(cell)
            cursor += jdatetime.timedelta(days=1)

        # نسبت یکنواخت ستون‌ها
        for col in range(7):
            self.grid.setColumnStretch(col, 1)
        for row in range(6):
            self.grid.setRowStretch(row, 1)

    @staticmethod
    def _cheques_between(start_key: str, end_key: str):
        """چک‌های pending در بازهٔ تاریخ شمسی."""
        try:
            from database.connection import db_session

            with db_session(commit=False) as c:
                c.execute(
                    """
                    SELECT id, direction, person_id, person_name, account_id, amount, due_date,
                           cheque_number, bank_name, status, invoice_id, description
                    FROM cheques
                    WHERE status='pending' AND due_date >= ? AND due_date <= ?
                    ORDER BY due_date ASC
                    """,
                    (start_key, end_key),
                )
                rows = c.fetchall()
            result = {}
            for row in rows:
                d = {
                    "id": row[0],
                    "direction": row[1],
                    "person_id": row[2],
                    "person_name": row[3],
                    "account_id": row[4],
                    "amount": row[5],
                    "due_date": row[6],
                    "cheque_number": row[7],
                    "bank_name": row[8],
                    "status": row[9],
                    "invoice_id": row[10],
                    "description": row[11],
                }
                result.setdefault(d["due_date"], []).append(d)
            return result
        except Exception:
            return {}
