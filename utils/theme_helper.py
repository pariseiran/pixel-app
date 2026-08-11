"""
کمک‌کننده‌ی یکپارچه‌ی تغییر تم - تنها نقطه‌ای در کل برنامه که تم تنظیم
می‌شود. قبلاً چند جای مختلف (main.py، login.py، main_window.py،
settings.py) هرکدام جداگانه تم را تنظیم می‌کردند و برگشتن از تم روشن به
تیره گاهی در لحظه اثر نمی‌کرد. این ماژول هم منبع واحد است و هم با یک
ترفند اجباری (resize جزئی) تضمین می‌کند که پنجره واقعاً از نو رسم شود -
نه فقط QSS آن دوباره محاسبه شود.
"""

from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import QApplication, QWidget
from qfluentwidgets import setTheme, Theme, isDarkTheme

from services.settings_service import SettingsService


def apply_dialog_theme(widget):
    """اعمال پس‌زمینه و رنگ متن هماهنگ با تم فعلی روی دیالوگ‌های خام Qt
    (QDialog) که برخلاف ویجت‌های qFluentWidgets خودشان تم را دنبال نمی‌کنند.

    بدون این کار، در تم تیره یک صفحهٔ سفید ناخوانا دیده می‌شود (مثل
    گردش حساب، انتخاب مشتری/کالا).
    """
    dark = isDarkTheme()
    if dark:
        bg = "#2b2b2b"
        fg = "#e8e8e8"
        border = "rgba(255,255,255,0.08)"
    else:
        bg = "#f5f5f5"
        fg = "#1a1a1a"
        border = "rgba(0,0,0,0.08)"

    widget.setStyleSheet(f"""
        QDialog, QWidget {{
            background-color: {bg};
            color: {fg};
        }}
        QLabel {{
            color: {fg};
            background: transparent;
        }}
    """)


def get_saved_theme_enum():
    theme_value = SettingsService.get("theme", "dark")
    return Theme.DARK if theme_value == "dark" else Theme.LIGHT


def _force_repaint(window):
    """اجبار پنجره به بازسازی کامل سطح رسم (نه فقط QSS).

    یک تغییر جزئی و بلافاصله بازگشتِ اندازه (۱ پیکسل) باعث می‌شود ویندوز/کیوت
    کل سطح پنجره را از نو رسم کند - این مشکل شناخته‌شده‌ای که گاهی بعد از
    setTheme() برگشتن از روشن به تیره در لحظه دیده نمی‌شود را برطرف می‌کند.
    """
    try:
        if not window.isVisible():
            return
        geo = window.geometry()
        window.resize(geo.width() + 1, geo.height())
        window.resize(geo.width(), geo.height())
    except RuntimeError:
        pass


def _refresh_all_windows():
    app = QApplication.instance()
    if app is None:
        return

    for window in app.topLevelWidgets():
        try:
            for child in window.findChildren(QWidget):
                style = child.style()
                style.unpolish(child)
                style.polish(child)
                child.update()
            style = window.style()
            style.unpolish(window)
            style.polish(window)
            window.update()
        except RuntimeError:
            continue
        _force_repaint(window)


def apply_theme(theme_value, persist=True):
    """
    theme_value: 'dark' یا 'light'

    تم را اعمال می‌کند، در دیتابیس ذخیره می‌کند (اختیاری) و با کمی تأخیر
    (بعد از پایان رویداد جاری، مثلاً کلیک روی کمبوباکس تم) همه‌ی
    پنجره‌های باز (پنجره اصلی، دیالوگ‌های باز، فرم‌ها) را وادار به
    بازسازی کامل ظاهر می‌کند - این شامل تمام فرم‌ها، جدول‌ها، سلول‌ها و
    دکمه‌ها می‌شود چون QApplication.topLevelWidgets() + findChildren همه‌ی
    ویجت‌های زندهٔ برنامه را پوشش می‌دهد.
    """
    theme_value = "dark" if theme_value == "dark" else "light"
    theme_enum = Theme.DARK if theme_value == "dark" else Theme.LIGHT

    setTheme(theme_enum)

    if persist:
        SettingsService.set("theme", theme_value)

    QTimer.singleShot(0, _refresh_all_windows)
    # یک بار هم با کمی تأخیر بیشتر تکرار می‌کنیم چون بعضی افکت‌های
    # پس‌زمینه (مثل سایه‌ی کارت‌ها) یک فریم دیرتر به‌روزرسانی می‌شوند
    QTimer.singleShot(150, _refresh_all_windows)
