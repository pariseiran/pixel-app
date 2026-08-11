import logging

from database.connection import db_session

logger = logging.getLogger(__name__)

DEFAULTS = {
    "theme": "dark",
    "company_name": "سامانه حسابداری شخصی پیکسل",
}


class SettingsService:
    """سرویس تنظیمات (کلید-مقدار) - از db_session (کانکشن‌منیجر واحد) استفاده می‌کند."""

    @staticmethod
    def get(key, default=None):
        try:
            with db_session(commit=False) as c:
                c.execute("SELECT value FROM settings WHERE key=?", (key,))
                row = c.fetchone()
            if row is not None:
                return row[0]
            return DEFAULTS.get(key, default)
        except Exception:
            logger.exception("Error in SettingsService.get")
            return DEFAULTS.get(key, default)

    @staticmethod
    def set(key, value):
        try:
            with db_session() as c:
                c.execute(
                    "INSERT INTO settings (key, value) VALUES (?, ?) "
                    "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                    (key, str(value)),
                )
            return True
        except Exception:
            logger.exception("Error in SettingsService.set")
            return False
