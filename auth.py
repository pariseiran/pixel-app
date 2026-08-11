"""
مدیریت احراز هویت کاربران.

نسخهٔ قبلی این فایل یک دیکشنری هاردکد (`{"admin": "admin", "user": "user"}`)
در حافظه داشت که:
  - با رمز عبور متن‌ساده (plaintext) کار می‌کرد،
  - هیچ ارتباطی با صفحهٔ «مدیریت کاربران» در UI نداشت (آن صفحه هم لیست
    ساختگی جداگانه‌ای نمایش می‌داد) - یعنی یک منبع داده‌ی یتیم و غیرقابل
    مدیریت از داخل برنامه بود.

اکنون کاربران واقعاً در جدول `users` دیتابیس ذخیره می‌شوند، رمز عبور با
PBKDF2-HMAC-SHA256 و salt هش می‌شود و صفحهٔ «مدیریت کاربران» مستقیماً همین
جدول را می‌خواند و می‌نویسد.
"""

import logging

from database.models import User

logger = logging.getLogger(__name__)


class AuthManager:
    """مدیریت احراز هویت کاربران (مبتنی بر دیتابیس)"""

    _current_user: User | None = None

    @classmethod
    def ensure_default_admin(cls):
        """اگر هیچ کاربری در دیتابیس نبود، یک ادمین پیش‌فرض بساز.

        این جایگزین لاگین خودکار قبلی (`AuthManager.login("admin", "admin")`
        در main.py) می‌شود که همیشه بدون بررسی رمز عبور، دسترسی ادمین
        می‌داد. حالا فقط یک‌بار (وقتی دیتابیس خالی است) یک حساب پیش‌فرض
        ساخته می‌شود و کاربر باید واقعاً وارد شود.
        """
        if User.count() == 0:
            admin = User(username="admin", role="admin", is_active=1)
            admin.set_password("admin")
            admin.save()
            logger.warning("No users found - created default admin/admin account")

    @classmethod
    def login(cls, username: str, password: str) -> bool:
        user = User.get_by_username((username or "").strip())
        if user and user.is_active and user.check_password(password):
            cls._current_user = user
            logger.info("User logged in", extra={"username": username})
            return True
        logger.info("Failed login attempt", extra={"username": username})
        return False

    @classmethod
    def logout(cls):
        cls._current_user = None

    @classmethod
    def get_current_user(cls) -> str:
        return cls._current_user.username if cls._current_user else None

    @classmethod
    def get_current_user_obj(cls) -> User:
        return cls._current_user

    @classmethod
    def is_admin(cls) -> bool:
        return bool(cls._current_user and cls._current_user.role == "admin")

    @classmethod
    def is_logged_in(cls) -> bool:
        return cls._current_user is not None
