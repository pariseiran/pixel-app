import logging

from database.models import User
from auth import AuthManager
from utils.events import events

logger = logging.getLogger(__name__)


class UserService:
    """سرویس مدیریت کاربران - پشتیبان واقعی صفحهٔ «مدیریت کاربران»
    (قبلاً آن صفحه فقط یک لیست هاردکد نمایش می‌داد و به هیچ داده‌ای وصل نبود)."""

    ROLE_LABELS = {"admin": "مدیر", "user": "کاربر"}

    @staticmethod
    def get_all():
        try:
            return User.get_all()
        except Exception:
            logger.exception("Error in UserService.get_all")
            return []

    @staticmethod
    def get_by_id(user_id):
        try:
            return User.get_by_id(user_id)
        except Exception:
            logger.exception("Error in UserService.get_by_id")
            return None

    @staticmethod
    def create_user(username, password, role="user", is_active=True):
        username = (username or "").strip()
        if not username:
            return None, "نام کاربری الزامی است"
        if not password or len(password) < 4:
            return None, "رمز عبور باید حداقل ۴ کاراکتر باشد"
        if User.get_by_username(username):
            return None, "این نام کاربری قبلاً استفاده شده است"

        user = User(username=username, role=role, is_active=1 if is_active else 0)
        user.set_password(password)
        user.save()
        events.user_changed.emit()
        return user, "کاربر با موفقیت ایجاد شد"

    @staticmethod
    def update_user(user_id, username=None, password=None, role=None, is_active=None):
        user = User.get_by_id(user_id)
        if not user:
            return None, "کاربر پیدا نشد"

        if username:
            username = username.strip()
            existing = User.get_by_username(username)
            if existing and existing.id != user.id:
                return None, "این نام کاربری قبلاً استفاده شده است"
            user.username = username

        if password:
            if len(password) < 4:
                return None, "رمز عبور باید حداقل ۴ کاراکتر باشد"
            user.set_password(password)

        if role:
            user.role = role

        if is_active is not None:
            user.is_active = 1 if is_active else 0

        user.save()
        events.user_changed.emit()
        return user, "کاربر با موفقیت ویرایش شد"

    @staticmethod
    def delete(user_id):
        try:
            user = User.get_by_id(user_id)
            if not user:
                return False, "کاربر پیدا نشد"

            if User.count() <= 1:
                return False, "امکان حذف آخرین کاربر سیستم وجود ندارد!"

            current = AuthManager.get_current_user_obj()
            if current and current.id == user.id:
                return False, "امکان حذف کاربری که با آن وارد شده‌اید وجود ندارد!"

            user.delete()
            events.user_changed.emit()
            return True, "کاربر با موفقیت حذف شد"
        except Exception as e:
            logger.exception("Error in UserService.delete")
            return False, f"خطا در حذف: {str(e)}"
