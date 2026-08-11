from PyQt6.QtCore import Qt
from qfluentwidgets import InfoBar, InfoBarPosition
from widgets.base_dialog import BaseDialog
from services.user_service import UserService


class UserDialog(BaseDialog):
    """دیالوگ افزودن/ویرایش کاربر - متصل به جدول واقعی users."""

    def __init__(self, parent=None, user=None):
        self.user = user
        title = "ویرایش کاربر" if user else "افزودن کاربر جدید"
        super().__init__(title, "اطلاعات کاربر را وارد کنید", parent)
        self.setup_ui()
        self.load_data()
        self.add_buttons(self.save)

    def setup_ui(self):
        form = self.create_form()

        self.username_input = self.create_input("نام کاربری")
        form.addRow("نام کاربری:", self.username_input)

        self.password_input = self.create_input(
            "رمز جدید (خالی = بدون تغییر)" if self.user else "رمز عبور"
        )
        self.password_input.setEchoMode(self.password_input.EchoMode.Password)
        form.addRow("رمز عبور:", self.password_input)

        self.role_combo = self.create_combo([
            ("کاربر عادی", "user"),
            ("مدیر", "admin"),
        ])
        form.addRow("نقش:", self.role_combo)

        self.active_combo = self.create_combo([
            ("فعال", True),
            ("غیرفعال", False),
        ])
        form.addRow("وضعیت:", self.active_combo)

        self.main_layout.addLayout(form)

    def load_data(self):
        if not self.user:
            return
        self.username_input.setText(self.user.username)
        for i in range(self.role_combo.count()):
            if self.role_combo.itemData(i) == self.user.role:
                self.role_combo.setCurrentIndex(i)
                break
        for i in range(self.active_combo.count()):
            if self.active_combo.itemData(i) == bool(self.user.is_active):
                self.active_combo.setCurrentIndex(i)
                break

    def _warn(self, text):
        InfoBar.warning(
            title="خطا",
            content=text,
            orient=Qt.Orientation.Horizontal,
            isClosable=True,
            position=InfoBarPosition.TOP,
            duration=2500,
            parent=self,
        )

    def save(self):
        username = self.username_input.text().strip()
        password = self.password_input.text().strip()
        role = self.role_combo.currentData()
        is_active = self.active_combo.currentData()

        if self.user:
            result_user, message = UserService.update_user(
                self.user.id, username=username, password=password or None,
                role=role, is_active=is_active,
            )
        else:
            if not password:
                self._warn("رمز عبور الزامی است")
                return
            result_user, message = UserService.create_user(
                username=username, password=password, role=role, is_active=is_active,
            )

        if result_user is None:
            self._warn(message)
            return

        self.accept()
