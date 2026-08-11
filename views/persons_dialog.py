from PyQt6.QtWidgets import QVBoxLayout, QGridLayout
from PyQt6.QtCore import Qt
from widgets.base_dialog import BaseDialog
from database.models import Person
from utils.validators import validate_phone, validate_email
from qfluentwidgets import InfoBar, InfoBarPosition, CardWidget, StrongBodyLabel, CaptionLabel
from utils.events import events


class PersonDialog(BaseDialog):
    def __init__(self, parent=None, person=None, default_type="customer"):
        self.person = person
        self.next_id = None
        self.default_type = default_type
        self._initializing = True
        
        if person:
            title = "ویرایش شخص"
            self.next_id = person.id
        else:
            title = "افزودن شخص جدید"
            self.next_id = Person.get_next_id()
        
        super().__init__(title, "اطلاعات شخص را وارد کنید", parent)
        
        self.setup_ui()
        self.load_data()
        self._apply_default_type()
        self.connect_signals()
        
        self._initializing = False
    
    def setup_ui(self):
        form_container = CardWidget(self)
        form_container.setObjectName("personFormContainer")

        form = QVBoxLayout(form_container)
        form.setContentsMargins(16, 16, 16, 16)
        form.setSpacing(12)
        form.setAlignment(Qt.AlignmentFlag.AlignRight)
        # Layout objects don't have setLayoutDirection; set it on the container widget
        form_container.setLayoutDirection(Qt.LayoutDirection.RightToLeft)

        form_grid = QGridLayout()
        form_grid.setContentsMargins(0, 0, 0, 0)
        form_grid.setSpacing(12)
        form_grid.setColumnStretch(1, 1)
        form_grid.setColumnMinimumWidth(0, 90)
        form_grid.setAlignment(Qt.AlignmentFlag.AlignRight)

        # شناسه (فقط نمایشی)
        id_label = CaptionLabel(str(self.next_id))
        self._add_field_row(form_grid, "شناسه:", id_label, 0)

        # نام
        self.name_input = self.create_input("نام و نام خانوادگی")
        self.name_input.setMinimumWidth(260)
        self.name_input.setFixedHeight(34)
        self.name_input.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.name_input.setAlignment(Qt.AlignmentFlag.AlignRight)
        self._add_field_row(form_grid, "نام:", self.name_input, 1)

        # تلفن
        self.phone_input = self.create_input("۰۹۱۲۳۴۵۶۷۸۹")
        self.phone_input.setMinimumWidth(260)
        self.phone_input.setFixedHeight(34)
        self.phone_input.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.phone_input.setAlignment(Qt.AlignmentFlag.AlignRight)
        self._add_field_row(form_grid, "تلفن:", self.phone_input, 2)

        # ایمیل
        self.email_input = self.create_input("example@email.com")
        self.email_input.setMinimumWidth(260)
        self.email_input.setFixedHeight(34)
        self.email_input.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.email_input.setAlignment(Qt.AlignmentFlag.AlignRight)
        self._add_field_row(form_grid, "ایمیل:", self.email_input, 3)

        # آدرس
        self.address_input = self.create_input("آدرس کامل")
        self.address_input.setMinimumWidth(260)
        self.address_input.setFixedHeight(34)
        self.address_input.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.address_input.setAlignment(Qt.AlignmentFlag.AlignRight)
        self._add_field_row(form_grid, "آدرس:", self.address_input, 4)

        # نوع
        self.type_combo = self.create_combo([
            ("مشتری", "customer"),
            ("تامین‌کننده", "supplier"),
            ("هر دو", "both")
        ])
        self.type_combo.setMinimumWidth(260)
        self.type_combo.setFixedHeight(34)
        self.type_combo.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self._add_field_row(form_grid, "نوع:", self.type_combo, 5)

        # حساب پیش‌فرض (اختیاری) - برای دریافت/پرداخت سریع‌تر با این شخص
        from services.account_service import AccountService
        self.account_combo = self.create_combo([("— بدون حساب پیش‌فرض —", None)])
        for acc in AccountService.get_all():
            self.account_combo.addItem(f"{acc['name']} ({AccountService.TYPE_LABELS.get(acc['type'], acc['type'])})", userData=acc["id"])
        self.account_combo.setMinimumWidth(260)
        self.account_combo.setFixedHeight(34)
        self.account_combo.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self._add_field_row(form_grid, "حساب پیش‌فرض:", self.account_combo, 6)

        form.addLayout(form_grid)
        self.main_layout.addWidget(form_container)
        self.add_buttons(self.save)

    def _add_field_row(self, form_grid, label_text, widget, row_index):
        label = StrongBodyLabel(label_text)
        label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        label.setMinimumWidth(90)
        form_grid.addWidget(label, row_index, 0, alignment=Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        form_grid.addWidget(widget, row_index, 1, alignment=Qt.AlignmentFlag.AlignRight)
    
    def load_data(self):
        if not self.person:
            return
        
        self.name_input.setText(self.person.name)
        self.phone_input.setText(self.person.phone or "")
        self.email_input.setText(self.person.email or "")
        self.address_input.setText(self.person.address or "")
        
        if self.person.type:
            for i in range(self.type_combo.count()):
                if self.type_combo.itemData(i) == self.person.type:
                    self.type_combo.setCurrentIndex(i)
                    break

        if self.person.account_id:
            idx = self.account_combo.findData(self.person.account_id)
            if idx >= 0:
                self.account_combo.setCurrentIndex(idx)

    def _apply_default_type(self):
        """در حالت افزودن (نه ویرایش)، نوع پیش‌فرض را از پیش انتخاب می‌کند
        (مثلاً وقتی از داخل فاکتور خرید، دیالوگ «تامین‌کننده جدید» باز می‌شود)."""
        if self.person:
            return
        for i in range(self.type_combo.count()):
            if self.type_combo.itemData(i) == self.default_type:
                self.type_combo.setCurrentIndex(i)
                break
    
    def connect_signals(self):
        # در این دیالوگ Signal خاصی نیاز نیست
        pass
    
    def save(self):
        name = self.name_input.text().strip()
        phone = self.phone_input.text().strip()
        email = self.email_input.text().strip()
        address = self.address_input.text().strip()
        person_type = self.type_combo.currentData()
        
        if not name:
            InfoBar.warning(
                title="خطا",
                content="لطفاً نام را وارد کنید!",
                orient=Qt.Orientation.Horizontal,
                isClosable=True,
                position=InfoBarPosition.TOP,
                duration=2000,
                parent=self
            )
            return
        
        if phone and not validate_phone(phone):
            InfoBar.warning(
                title="خطا",
                content="شماره تلفن معتبر نیست!",
                orient=Qt.Orientation.Horizontal,
                isClosable=True,
                position=InfoBarPosition.TOP,
                duration=2000,
                parent=self
            )
            return
        
        if email and not validate_email(email):
            InfoBar.warning(
                title="خطا",
                content="ایمیل معتبر نیست!",
                orient=Qt.Orientation.Horizontal,
                isClosable=True,
                position=InfoBarPosition.TOP,
                duration=2000,
                parent=self
            )
            return
        
        if self.person:
            person = self.person
        else:
            person = Person()
            person.id = self.next_id
        
        person.name = name
        person.phone = phone
        person.email = email
        person.address = address
        person.type = person_type
        person.account_id = self.account_combo.currentData()
        person.save()
        events.person_changed.emit()
        
        self.accept()