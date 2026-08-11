# main.py
import logging
import os
import sys
import traceback

PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

# قبل از ساخت QApplication: مسیر فونت برنامه را به Qt بده
# (رفع هشدار Cannot find font directory در PyQt6 ویندوز)
_FONT_DIR = os.path.join(PROJECT_ROOT, "fonts")
if os.path.isdir(_FONT_DIR):
    os.environ.setdefault("QT_QPA_FONTDIR", _FONT_DIR)

from PyQt6.QtWidgets import QApplication, QMessageBox
from PyQt6.QtCore import Qt, qInstallMessageHandler, QtMsgType
from PyQt6.QtGui import QFont, QFontDatabase


def _qt_message_handler(mode, context, message):
    """نادیده گرفتن هشدار بی‌ضرر فونت از QFluentWidgets."""
    if message and "setPointSize" in message and "<= 0" in message:
        return
    # بقیه پیام‌ها را مثل قبل چاپ کن
    try:
        sys.__stderr__.write(message + "\n")
    except Exception:
        pass
from qfluentwidgets import setTheme, Theme

from main_window import MainWindow
from login import LoginWindow
from database.connection import create_tables
from auth import AuthManager
from services.settings_service import SettingsService
from utils.theme_helper import apply_theme
from utils.logger import (
    LoggingApplication,
    exception_hook,
    install_click_logger,
    setup_logging,
)


def _load_app_font(app):
    """فونت وزیرمتن را لود می‌کند؛ در صورت شکست به Segoe UI برمی‌گردد."""
    font_dir = os.path.join(PROJECT_ROOT, "fonts")
    regular = os.path.join(font_dir, "Vazirmatn-Regular.ttf")
    family = None

    if os.path.isdir(font_dir):
        for name in os.listdir(font_dir):
            if name.lower().endswith((".ttf", ".otf")):
                path = os.path.join(font_dir, name)
                font_id = QFontDatabase.addApplicationFont(path)
                if font_id != -1 and name.lower().startswith("vazirmatn-regular"):
                    families = QFontDatabase.applicationFontFamilies(font_id)
                    if families:
                        family = families[0]

    if family:
        font = QFont(family)
        font.setPointSize(11)
        if font.pointSize() <= 0:
            font.setPointSize(11)
        app.setFont(font)
        logging.getLogger("app").info("Vazirmatn font loaded: %s", family)
        return

    font = QFont("Segoe UI")
    font.setPointSize(10)
    app.setFont(font)
    logging.getLogger("app").warning(
        "Vazirmatn not available (path=%s exists=%s), using Segoe UI",
        regular,
        os.path.exists(regular),
    )


if __name__ == "__main__":
    try:
        setup_logging()
        sys.excepthook = exception_hook
        logging.getLogger("app").info("Application startup begins")

        qInstallMessageHandler(_qt_message_handler)
        app = LoggingApplication(sys.argv)
        install_click_logger(app)

        app.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        _load_app_font(app)

        create_tables()
        apply_theme(SettingsService.get("theme", "dark"), persist=False)
        AuthManager.ensure_default_admin()

        windows = {}

        def on_login_success():
            try:
                windows["login"].close()
                windows["main"] = MainWindow()
                windows["main"].show()
                windows["main"].raise_()
                windows["main"].activateWindow()
                logging.getLogger("app").info("User authenticated, main window shown")
            except Exception:
                logging.getLogger("app").exception("Failed to open main window")
                traceback.print_exc()
                QMessageBox.critical(
                    None,
                    "خطا در باز شدن برنامه",
                    "بعد از ورود، پنجره اصلی باز نشد.\n\n" + traceback.format_exc()[-800:],
                )

        windows["login"] = LoginWindow(on_login_success)
        windows["login"].show()
        windows["login"].raise_()
        windows["login"].activateWindow()
        logging.getLogger("app").info("Login window shown")

        sys.exit(app.exec())
    except Exception:
        traceback.print_exc()
        try:
            app_inst = QApplication.instance()
            if app_inst is not None:
                QMessageBox.critical(
                    None,
                    "خطای اجرای برنامه",
                    traceback.format_exc()[-1200:],
                )
        except Exception:
            pass
        sys.exit(1)
