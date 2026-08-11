from qfluentwidgets import ComboBox, InfoBar, InfoBarPosition
from PyQt6.QtCore import Qt

from widgets.base_dialog import BaseDialog
from services.account_service import AccountService
from services.audit_service import AuditService
from auth import AuthManager
from utils.helpers import attach_live_price_formatting, to_number


class AccountDialog(BaseDialog):
    """دیالوگ افزودن/ویرایش حساب نقدی یا بانکی.

    رفع باگ: قبلاً فیلد «موجودی» فقط هنگام ساخت حساب جدید نمایش داده
    می‌شد و در حالت ویرایش اصلاً امکان اصلاح موجودی وجود نداشت.
    """

    def __init__(self, parent=None, account=None):
        self.account = account
        title = "ویرایش حساب" if account else "حساب جدید"
        super().__init__(title, "اطلاعات حساب را وارد کنید", parent)
        self.setup_ui()

    def setup_ui(self):
        form = self.create_form()

        self.name_input = self.create_input("نام حساب (مثلاً صندوق فروشگاه)")
        form.addRow("نام حساب:", self.name_input)

        self.type_combo = self.create_combo([
            ("صندوق نقدی", "cash"), ("حساب بانکی", "bank"), ("سایر", "other"),
        ])
        form.addRow("نوع حساب:", self.type_combo)

        balance_label = "موجودی اولیه (تومان):" if not self.account else "موجودی فعلی (تومان):"
        self.balance_input = self.create_input("0", "0")
        attach_live_price_formatting(self.balance_input)
        form.addRow(balance_label, self.balance_input)

        self.description_input = self.create_input("توضیحات (اختیاری)")
        form.addRow("توضیحات:", self.description_input)

        self.main_layout.addLayout(form)

        if self.account:
            self.name_input.setText(self.account["name"])
            index = self.type_combo.findData(self.account["type"])
            if index >= 0:
                self.type_combo.setCurrentIndex(index)
            self.balance_input.setText(str(self.account["balance"] or 0))
            self.description_input.setText(self.account["description"] or "")

        self.add_buttons(self.save)

    def _warn(self, text):
        InfoBar.warning(title="خطا", content=text, orient=Qt.Orientation.Horizontal,
                         isClosable=True, position=InfoBarPosition.TOP, duration=2500, parent=self)

    def save(self):
        name = self.name_input.text().strip()
        if not name:
            self._warn("نام حساب الزامی است!")
            return

        account_type = self.type_combo.currentData()
        description = self.description_input.text().strip()

        try:
            balance = to_number(self.balance_input.text())
        except ValueError:
            self._warn("موجودی باید یک عدد صحیح باشد!")
            return

        try:
            if self.account:
                old_balance = self.account["balance"]
                AccountService.update(self.account["id"], name=name, type=account_type,
                                       description=description, balance=balance)
                if old_balance != balance:
                    AuditService.log(
                        AuthManager.get_current_user(), "update", "حساب",
                        f"اصلاح دستی موجودی حساب «{name}» از {old_balance} به {balance} تومان"
                    )
                else:
                    AuditService.log(AuthManager.get_current_user(), "update", "حساب", f"ویرایش حساب «{name}»")
            else:
                AccountService.create(name, type=account_type, initial_balance=balance, description=description)
                AuditService.log(AuthManager.get_current_user(), "create", "حساب",
                                  f"ایجاد حساب «{name}» با موجودی اولیه {balance} تومان")
        except Exception as e:
            InfoBar.error(title="خطا", content=f"ذخیره‌سازی ناموفق بود: {str(e)}", orient=Qt.Orientation.Horizontal,
                           isClosable=True, position=InfoBarPosition.TOP, duration=3000, parent=self)
            return

        self.accept()
