from widgets.crud_page import CrudPage
from services.user_service import UserService
from utils.table_helpers import create_text_item, create_center_item
from views.users_dialog import UserDialog
from auth import AuthManager
from utils.events import events


class UsersWidget(CrudPage):
    """ویجت مدیریت کاربران (فقط ادمین).

    نسخهٔ قبلی این صفحه فقط یک لیست هاردکد (admin/user) نمایش می‌داد که
    به هیچ دیتابیسی متصل نبود - یعنی «داده‌ی یتیم». اکنون مستقیماً از
    UserService (که روی جدول واقعی users کار می‌کند) تغذیه می‌شود و
    امکان افزودن/ویرایش/حذف واقعی کاربر وجود دارد.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("usersWidget")
        events.user_changed.connect(self.load_data)

    def get_service(self):
        return UserService()

    def get_headers(self):
        return ["شناسه", "نام کاربری", "نقش", "وضعیت"]

    def get_column_widths(self):
        return [48, 145, 105, 85]

    def get_title(self):
        return "مدیریت کاربران"

    def get_search_placeholder(self):
        return "جستجوی کاربر..."

    def create_item(self, user, row):
        self.table.setItem(row, 0, create_center_item(user.id))
        self.table.setItem(row, 1, create_text_item(user.username))
        self.table.setItem(row, 2, create_text_item(UserService.ROLE_LABELS.get(user.role, user.role)))
        self.table.setItem(row, 3, create_center_item("فعال" if user.is_active else "غیرفعال"))

    def get_add_dialog(self):
        return UserDialog(self)

    def get_edit_dialog(self, user_id):
        user = UserService.get_by_id(user_id)
        if user:
            return UserDialog(self, user)
        return None

    def load_data(self):
        if not AuthManager.is_admin():
            self.show_warning("فقط مدیر سیستم به این بخش دسترسی دارد!")
            self.table.setRowCount(0)
            return
        super().load_data()

    def show_add_dialog(self):
        if not AuthManager.is_admin():
            self.show_warning("فقط مدیر سیستم می‌تواند کاربر اضافه کند!")
            return
        super().show_add_dialog()

    def edit_selected(self):
        if not AuthManager.is_admin():
            self.show_warning("فقط مدیر سیستم می‌تواند کاربر را ویرایش کند!")
            return
        super().edit_selected()

    def delete_selected(self):
        if not AuthManager.is_admin():
            self.show_warning("فقط مدیر سیستم می‌تواند کاربر را حذف کند!")
            return
        super().delete_selected()
