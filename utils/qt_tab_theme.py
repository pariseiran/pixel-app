"""
QTabWidget یک ویجت خام Qt است و بر خلاف کارت‌ها/دکمه‌ها/جدول‌های
qFluentWidgets، هیچ ارتباطی با سیستم تم برنامه ندارد؛ به همین دلیل صفحاتی
که از QTabWidget استفاده می‌کردند (فروش و انبار، مدیریت چک‌ها، مدیریت
مالی) در تم تیره یک پس‌زمینه‌ی سفید ثابت و متن ناخوانا نشان می‌دادند.

این تابع یک QTabWidget را با QSS متناسب با تم فعلی می‌آراید و به سیگنال
qconfig.themeChanged وصل می‌شود تا با هر بار تغییر تم (نه فقط یک‌بار در
لحظه‌ی ساخت)، ظاهرش را دوباره و به‌درستی از نو اعمال کند.
"""

from qfluentwidgets import qconfig, isDarkTheme


def _build_stylesheet():
    dark = isDarkTheme()
    text_color = "#e8e8e8" if dark else "#1a1a1a"
    muted_text = "#a0a0a0" if dark else "#5c5c5c"
    underline = "#2f9e97"
    hover_bg = "rgba(255,255,255,0.06)" if dark else "rgba(0,0,0,0.04)"

    return f"""
        QTabWidget::pane {{
            border: none;
            background: transparent;
            top: -1px;
        }}
        QTabBar {{
            background: transparent;
        }}
        QTabBar::tab {{
            background: transparent;
            color: {muted_text};
            padding: 8px 18px;
            margin-right: 4px;
            border: none;
            border-bottom: 2px solid transparent;
        }}
        QTabBar::tab:hover {{
            background: {hover_bg};
            border-radius: 4px;
        }}
        QTabBar::tab:selected {{
            color: {text_color};
            font-weight: bold;
            border-bottom: 2px solid {underline};
        }}
    """


def style_tab_widget(tab_widget):
    """اعمال ظاهر هماهنگ با تم روی یک QTabWidget و زنده نگه‌داشتن آن با
    تغییرات بعدی تم."""

    def _apply():
        try:
            tab_widget.setStyleSheet(_build_stylesheet())
        except RuntimeError:
            # ویجت از بین رفته - دیگر تلاش نکن
            pass

    _apply()
    qconfig.themeChanged.connect(_apply)
    return tab_widget
