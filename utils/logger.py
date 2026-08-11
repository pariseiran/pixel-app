import logging
import os
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

from PyQt6.QtCore import QObject, QEvent
from PyQt6.QtWidgets import QApplication, QAbstractButton

LOG_DIR = Path(__file__).resolve().parents[1] / "logs"
LOG_FILE = LOG_DIR / "app.log"


class ClickEventFilter(QObject):
    def eventFilter(self, obj, event):
        if event.type() == QEvent.Type.MouseButtonRelease and isinstance(obj, QAbstractButton):
            try:
                button_text = obj.text() if hasattr(obj, "text") else ""
                button_name = obj.objectName() or ""
                logging.getLogger("app.ui").info(
                    "Button clicked",
                    extra={
                        "button_text": button_text,
                        "button_name": button_name,
                        "button_class": obj.__class__.__name__,
                    },
                )
            except Exception:
                logging.getLogger("app").exception("Failed to record button click event")
        return super().eventFilter(obj, event)


def setup_logging():
    LOG_DIR.mkdir(parents=True, exist_ok=True)

    root_logger = logging.getLogger()
    root_logger.setLevel(logging.INFO)

    formatter = logging.Formatter(
        "%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    if not any(
        isinstance(handler, RotatingFileHandler) and handler.baseFilename == str(LOG_FILE)
        for handler in root_logger.handlers
    ):
        file_handler = RotatingFileHandler(
            filename=str(LOG_FILE),
            maxBytes=5 * 1024 * 1024,
            backupCount=5,
            encoding="utf-8",
        )
        file_handler.setFormatter(formatter)
        root_logger.addHandler(file_handler)

    return root_logger


class LoggingApplication(QApplication):
    def notify(self, receiver, event):
        try:
            return super().notify(receiver, event)
        except Exception:
            logging.getLogger("app.qt").exception("Unhandled exception in Qt event loop")
            return False


def install_click_logger(app):
    app.installEventFilter(ClickEventFilter(app))
    logging.getLogger("app").info("UI click logger installed")


def exception_hook(exc_type, exc_value, exc_tb):
    if exc_type == KeyboardInterrupt:
        sys.__excepthook__(exc_type, exc_value, exc_tb)
        return

    try:
        logging.getLogger("app").critical(
            "Uncaught exception", exc_info=(exc_type, exc_value, exc_tb)
        )
    except Exception:
        try:
            sys.stderr.write("Uncaught exception occurred while logging.\n")
            sys.stderr.write(str(exc_value) + "\n")
        except Exception:
            pass
    finally:
        sys.__excepthook__(exc_type, exc_value, exc_tb)
