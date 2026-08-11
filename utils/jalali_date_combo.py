"""کمبوباکس‌های تاریخ شمسی — سال همیشه ۴رقمی کامل (مثل ۱۴۰۵) نمایش داده می‌شود.

مشکل قبلی: عرض ثابت ۷۰px + RTL باعث می‌شد رقم اول سال (۱) بریده شود
و کاربر فقط «۴۰۵» ببیند.
"""

from __future__ import annotations

import jdatetime
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QComboBox, QHBoxLayout, QSizePolicy, QWidget


# عرض‌های استاندارد (پیکسل) — خوانا با فونت وزیرمتن
YEAR_WIDTH = 102
MONTH_WIDTH = 64
DAY_WIDTH = 64


def _fill_year(combo: QComboBox, year_from: int, year_to: int, current: int | None = None):
    combo.blockSignals(True)
    combo.clear()
    for y in range(year_from, year_to + 1):
        # متن نمایشی همیشه ۴رقمی؛ data همان int سال
        combo.addItem(f"{y:04d}", y)
    if current is None:
        current = jdatetime.date.today().year
    idx = combo.findData(current)
    if idx < 0:
        # اگر سال فعلی خارج از بازه بود، اضافه‌اش کن
        combo.addItem(f"{current:04d}", current)
        idx = combo.findData(current)
    combo.setCurrentIndex(max(0, idx))
    combo.blockSignals(False)


def _fill_month(combo: QComboBox, current: int | None = None):
    combo.blockSignals(True)
    combo.clear()
    for m in range(1, 13):
        combo.addItem(f"{m:02d}", m)
    if current is None:
        current = jdatetime.date.today().month
    combo.setCurrentIndex(max(0, min(11, current - 1)))
    combo.blockSignals(False)


def _fill_day(combo: QComboBox, current: int | None = None):
    combo.blockSignals(True)
    combo.clear()
    for d in range(1, 32):
        combo.addItem(f"{d:02d}", d)
    if current is None:
        current = jdatetime.date.today().day
    combo.setCurrentIndex(max(0, min(30, current - 1)))
    combo.blockSignals(False)


def style_date_combo(combo: QComboBox, kind: str = "year"):
    """استایل یکسان برای کمبوی تاریخ؛ اعداد LTR تا بریده نشوند."""
    combo.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
    combo.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
    combo.setMaxVisibleItems(12)
    if kind == "year":
        combo.setFixedWidth(YEAR_WIDTH)
        combo.setMinimumWidth(YEAR_WIDTH)
        combo.setMinimumContentsLength(4)
    elif kind == "month":
        combo.setFixedWidth(MONTH_WIDTH)
        combo.setMinimumWidth(MONTH_WIDTH)
        combo.setMinimumContentsLength(2)
    else:
        combo.setFixedWidth(DAY_WIDTH)
        combo.setMinimumWidth(DAY_WIDTH)
        combo.setMinimumContentsLength(2)
    # جلوگیری از elide شدن متن
    try:
        combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
    except Exception:
        pass


def setup_year_combo(
    combo: QComboBox,
    *,
    before: int = 5,
    after: int = 5,
    current: int | None = None,
):
    today_y = jdatetime.date.today().year
    if current is None:
        current = today_y
    _fill_year(combo, today_y - before, today_y + after, current)
    style_date_combo(combo, "year")


def setup_month_combo(combo: QComboBox, current: int | None = None):
    _fill_month(combo, current)
    style_date_combo(combo, "month")


def setup_day_combo(combo: QComboBox, current: int | None = None):
    _fill_day(combo, current)
    style_date_combo(combo, "day")


def setup_jalali_date_combos(
    year_combo: QComboBox,
    month_combo: QComboBox,
    day_combo: QComboBox,
    *,
    year_before: int = 5,
    year_after: int = 5,
    date_str: str | None = None,
):
    """هر سه کمبو را یکجا تنظیم می‌کند. date_str مثل 1405/01/15 اختیاری است."""
    y = m = d = None
    if date_str:
        try:
            parts = date_str.replace("-", "/").split("/")
            y, m, d = int(parts[0]), int(parts[1]), int(parts[2])
        except Exception:
            y = m = d = None
    setup_year_combo(year_combo, before=year_before, after=year_after, current=y)
    setup_month_combo(month_combo, current=m)
    setup_day_combo(day_combo, current=d)


def read_jalali_date(year_combo: QComboBox, month_combo: QComboBox, day_combo: QComboBox) -> str:
    """خروجی استاندارد YYYY/MM/DD با سال ۴رقمی."""
    y = year_combo.currentData()
    m = month_combo.currentData()
    d = day_combo.currentData()
    if y is None:
        try:
            y = int(year_combo.currentText())
        except Exception:
            y = jdatetime.date.today().year
    if m is None:
        m = month_combo.currentIndex() + 1
    if d is None:
        d = day_combo.currentIndex() + 1
    return f"{int(y):04d}/{int(m):02d}/{int(d):02d}"


def set_jalali_date(
    year_combo: QComboBox,
    month_combo: QComboBox,
    day_combo: QComboBox,
    date_str: str,
):
    """اعمال تاریخ YYYY/MM/DD روی کمبوها."""
    try:
        parts = date_str.replace("-", "/").split("/")
        y, m, d = int(parts[0]), int(parts[1]), int(parts[2])
    except Exception:
        return
    yi = year_combo.findData(y)
    if yi < 0:
        year_combo.addItem(f"{y:04d}", y)
        yi = year_combo.findData(y)
    if yi >= 0:
        year_combo.setCurrentIndex(yi)
    mi = month_combo.findData(m)
    if mi >= 0:
        month_combo.setCurrentIndex(mi)
    di = day_combo.findData(d)
    if di >= 0:
        day_combo.setCurrentIndex(di)
