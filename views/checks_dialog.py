import jdatetime
from PyQt6.QtWidgets import QHBoxLayout, QComboBox
from PyQt6.QtCore import Qt
from qfluentwidgets import BodyLabel, PushButton, InfoBar, InfoBarPosition, setFont

from widgets.base_dialog import BaseDialog
from services.account_service import AccountService
from services.cheque_service import ChequeService
from services.audit_service import AuditService
from auth import AuthManager
from views.sales_dialogs import SelectCustomerDialog
from utils.helpers import attach_live_price_formatting, to_number


class ChequeDialog(BaseDialog):
    """دیالوگ ثبت چک دستی (مستقل از فاکتور) - دریافتی از مشتری یا صادره به تامین‌کننده."""

    def __init__(self, parent=None, direction="received"):
        self.direction = direction
        self.person = None
        person_label = "مشتری" if direction == "received" else "تامین‌کننده"
        title = f"ثبت چک {'دریافتی' if direction == 'received' else 'صادره'}"
        super().__init__(title, f"طرف حساب: {person_label}", parent)
        self.resize(480, 520)
        self.setup_ui()

    def setup_ui(self):
        form = self.create_form()

        person_layout = QHBoxLayout()
        self.person_label_widget = BodyLabel("انتخاب نشده")
        setFont(self.person_label_widget, 10)
        person_layout.addWidget(self.person_label_widget)
        btn_select_person = PushButton("انتخاب")
        btn_select_person.clicked.connect(self.select_person)
        person_layout.addWidget(btn_select_person)
        form.addRow("طرف حساب:", person_layout)

        self.amount_input = self.create_input("مبلغ چک (تومان)")
        attach_live_price_formatting(self.amount_input)
        form.addRow("مبلغ:", self.amount_input)

        date_layout = QHBoxLayout()
        from utils.jalali_date_combo import setup_jalali_date_combos

        self.year_combo = QComboBox()
        self.month_combo = QComboBox()
        self.day_combo = QComboBox()
        setup_jalali_date_combos(
            self.year_combo, self.month_combo, self.day_combo,
            year_before=0, year_after=5,
        )
        date_layout.addWidget(self.year_combo)
        date_layout.addWidget(self.month_combo)
        date_layout.addWidget(self.day_combo)
        form.addRow("تاریخ سررسید:", date_layout)

        self.cheque_number_input = self.create_input("شماره چک")
        form.addRow("شماره چک:", self.cheque_number_input)

        self.bank_name_input = self.create_input("نام بانک")
        form.addRow("نام بانک:", self.bank_name_input)

        self.account_combo = QComboBox()
        self.account_combo.addItem("— بدون حساب —", None)
        for acc in AccountService.get_all():
            self.account_combo.addItem(f"{acc['name']} ({AccountService.TYPE_LABELS.get(acc['type'], acc['type'])})", acc["id"])
        form.addRow("حساب مرتبط:", self.account_combo)

        self.description_input = self.create_input("توضیحات (اختیاری)")
        form.addRow("توضیحات:", self.description_input)

        self.main_layout.addLayout(form)
        self.add_buttons(self.save)

    def select_person(self):
        person_type = "customer" if self.direction == "received" else "supplier"
        dialog = SelectCustomerDialog(self, person_type=person_type)
        if dialog.exec():
            self.person = dialog.selected_customer
            self.person_label_widget.setText(self.person.name)

    def _warn(self, text):
        InfoBar.warning(
            title="خطا", content=text, orient=Qt.Orientation.Horizontal,
            isClosable=True, position=InfoBarPosition.TOP, duration=2500, parent=self,
        )

    def save(self):
        if not self.person:
            self._warn("لطفاً طرف حساب چک را انتخاب کنید!")
            return
        try:
            amount = to_number(self.amount_input.text())
        except ValueError:
            amount = 0
        if amount <= 0:
            self._warn("مبلغ چک باید بزرگ‌تر از صفر باشد!")
            return
        if not self.cheque_number_input.text().strip():
            self._warn("لطفاً شماره چک را وارد کنید!")
            return

        from utils.jalali_date_combo import read_jalali_date
        due_date = read_jalali_date(self.year_combo, self.month_combo, self.day_combo)

        ChequeService.create(
            direction=self.direction,
            person_id=self.person.id,
            person_name=self.person.name,
            amount=amount,
            due_date=due_date,
            cheque_number=self.cheque_number_input.text().strip(),
            bank_name=self.bank_name_input.text().strip(),
            account_id=self.account_combo.currentData(),
            description=self.description_input.text().strip(),
        )
        AuditService.log(
            AuthManager.get_current_user(), "create", "چک",
            f"ثبت چک {'دریافتی' if self.direction == 'received' else 'صادره'} به مبلغ {amount} تومان از/به {self.person.name}"
        )
        self.accept()
