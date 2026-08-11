import logging

from PyQt6.QtWidgets import QSizePolicy, QWidget, QVBoxLayout, QHBoxLayout
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont, QKeySequence, QShortcut
from qfluentwidgets import (
    TableWidget, PushButton, FluentIcon,
    InfoBar, InfoBarPosition, BodyLabel, setFont,
    LineEdit, MessageBox
)

from utils.table_helpers import setup_rtl_table, configure_table_sizing, fill_table_columns
from auth import AuthManager
from services.audit_service import AuditService

logger = logging.getLogger(__name__)


class CrudPage(QWidget):
    #: اگر True باشد، دکمه‌ی حذف فقط برای مدیر سیستم فعال است.
    admin_only_delete = False

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName(self.__class__.__name__)
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self._shown_once = False
        self.setup_ui()
        self._apply_permissions()
        self._install_shortcuts()
        self.load_data()

    def showEvent(self, event):
        """هر بار که صفحه دوباره دیده می‌شود، داده را تازه می‌کند."""
        super().showEvent(event)
        if self._shown_once:
            self.load_data()
        self._shown_once = True
        fill_table_columns(self.table)


    def _install_shortcuts(self):
        """میانبرهای استاندارد برای کاهش وابستگی به موس."""
        QShortcut(QKeySequence("F5"), self, activated=self.load_data)
        QShortcut(QKeySequence("Ctrl+R"), self, activated=self.load_data)
        QShortcut(QKeySequence("Ctrl+N"), self, activated=self.show_add_dialog)
        QShortcut(QKeySequence("Insert"), self, activated=self.show_add_dialog)
        QShortcut(QKeySequence("Ctrl+E"), self, activated=self.edit_selected)
        QShortcut(QKeySequence("F2"), self, activated=self.edit_selected)
        QShortcut(QKeySequence(Qt.Key.Key_Delete), self, activated=self.delete_selected)
        QShortcut(QKeySequence("Ctrl+F"), self, activated=lambda: self.search_input.setFocus())

    def get_service(self):
        raise NotImplementedError("Subclasses must implement get_service()")

    def get_headers(self):
        raise NotImplementedError("Subclasses must implement get_headers()")

    def get_column_widths(self):
        return None

    def get_stretch_columns(self):
        """فقط ستون نام (معمولاً ایندکس ۱) فضای اضافه می‌گیرد؛ مبالغ ثابت می‌مانند."""
        return [1]

    def get_title(self):
        raise NotImplementedError("Subclasses must implement get_title()")

    def create_item(self, item, row):
        raise NotImplementedError("Subclasses must implement create_item()")

    def get_add_dialog(self):
        raise NotImplementedError("Subclasses must implement get_add_dialog()")

    def get_edit_dialog(self, item_id):
        raise NotImplementedError("Subclasses must implement get_edit_dialog()")

    def get_search_placeholder(self):
        return "جستجو..."

    def setup_extra_toolbar_buttons(self, toolbar_layout):
        """زیرکلاس‌ها دکمهٔ اضافه (مثل چاپ) را اینجا به نوار ابزار اضافه می‌کنند."""
        pass

    def get_item_id(self, row):
        item = self.table.item(row, 0)
        if item is None:
            raise ValueError("ردیف انتخاب‌شده داده‌ای ندارد")
        return int(item.text())

    def setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(10)
        layout.setContentsMargins(12, 10, 12, 10)

        title = BodyLabel(self.get_title())
        setFont(title, 18, QFont.Weight.Bold)
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title)

        self.toolbar_layout = QHBoxLayout()
        toolbar_layout = self.toolbar_layout
        toolbar_layout.setAlignment(Qt.AlignmentFlag.AlignRight)

        self.search_input = LineEdit()
        self.search_input.setPlaceholderText(self.get_search_placeholder())
        self.search_input.setFixedWidth(200)
        self.search_input.textChanged.connect(self.search)
        toolbar_layout.addWidget(self.search_input)

        toolbar_layout.addStretch()

        self.btn_add = PushButton("➕ افزودن")
        self.btn_add.clicked.connect(self.show_add_dialog)
        toolbar_layout.addWidget(self.btn_add)

        self.btn_edit = PushButton("✏️ ویرایش")
        self.btn_edit.clicked.connect(self.edit_selected)
        toolbar_layout.addWidget(self.btn_edit)

        self.btn_delete = PushButton("🗑️ حذف")
        self.btn_delete.clicked.connect(self.delete_selected)
        toolbar_layout.addWidget(self.btn_delete)

        self.btn_refresh = PushButton("🔄")
        self.btn_refresh.setFixedWidth(50)
        self.btn_refresh.clicked.connect(self.load_data)
        toolbar_layout.addWidget(self.btn_refresh)

        # دکمه‌های اضافی زیرکلاس‌ها (مثل چاپ فاکتور)
        self.setup_extra_toolbar_buttons(toolbar_layout)

        layout.addLayout(toolbar_layout)

        self.table = TableWidget()
        headers = self.get_headers()
        self.table.setColumnCount(len(headers))
        self.table.setHorizontalHeaderLabels(headers)

        widths = self.get_column_widths()
        setup_rtl_table(self.table)
        configure_table_sizing(self.table, column_widths=widths, stretch=True, stretch_columns=self.get_stretch_columns())

        self.table.setAlternatingRowColors(True)
        self.table.setMinimumHeight(180)
        self.table.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.table.horizontalHeader().setStretchLastSection(False)
        self.table.setSelectionBehavior(TableWidget.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(TableWidget.SelectionMode.SingleSelection)
        self.table.setEditTriggers(TableWidget.EditTrigger.NoEditTriggers)
        self.table.itemDoubleClicked.connect(self.edit_selected)

        layout.addWidget(self.table, 1)  # جدول فضای عمودی را پر کند

        self.info_label = BodyLabel(
            "دوبارکلیک = ویرایش  |  F5 = به‌روزرسانی  |  Ctrl+N = افزودن  |  F2 = ویرایش  |  Delete = حذف  |  Ctrl+F = جستجو"
        )
        setFont(self.info_label, 9)
        self.info_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.info_label)

    def _apply_permissions(self):
        if self.admin_only_delete and not AuthManager.is_admin():
            self.btn_delete.setEnabled(False)
            self.btn_delete.setToolTip("این عملیات فقط برای مدیر سیستم مجاز است")

    def log_audit(self, action, details):
        AuditService.log(AuthManager.get_current_user(), action, self.get_title(), details)

    def load_data(self):
        self.table.setRowCount(0)
        try:
            data = self.get_service().get_all()
            logger.info(
                "CrudPage.load_data loaded items",
                extra={"count": len(data), "page": self.get_title()},
            )
            for row, item in enumerate(data):
                self.table.insertRow(row)
                self.create_item(item, row)
            if len(data) == 0:
                self.show_warning("هیچ داده‌ای در دیتابیس وجود ندارد!")
        except Exception as e:
            logger.exception("Error in CrudPage.load_data")
            self.show_error(f"خطا در بارگذاری داده‌ها: {str(e)}")

    def search(self):
        keyword = self.search_input.text().strip()
        if not keyword:
            self.load_data()
            return

        self.table.setRowCount(0)
        try:
            data = self.get_service().search(keyword)
            for row, item in enumerate(data):
                self.table.insertRow(row)
                self.create_item(item, row)
        except AttributeError:
            self.show_warning("جستجو در این صفحه پشتیبانی نمی‌شود")
            self.load_data()
        except Exception as e:
            self.show_error(f"خطا در جستجو: {str(e)}")

    def show_add_dialog(self):
        dialog = self.get_add_dialog()
        if dialog and dialog.exec():
            # پاک کردن فیلتر جستجو تا آیتم جدید حتماً دیده شود
            self.search_input.blockSignals(True)
            self.search_input.clear()
            self.search_input.blockSignals(False)
            self.load_data()
            self.log_audit("create", "افزودن آیتم جدید")
            self.show_success("آیتم با موفقیت اضافه شد!")

    def edit_selected(self):
        current_row = self.table.currentRow()
        if current_row == -1:
            self.show_warning("لطفاً یک آیتم را انتخاب کنید!")
            return

        try:
            item_id = self.get_item_id(current_row)
            dialog = self.get_edit_dialog(item_id)
            if dialog and dialog.exec():
                self.search_input.blockSignals(True)
                self.search_input.clear()
                self.search_input.blockSignals(False)
                self.load_data()
                self.log_audit("update", f"ویرایش آیتم (شناسه {item_id})")
                self.show_success("آیتم با موفقیت ویرایش شد!")
        except Exception as e:
            self.show_error(f"خطا در ویرایش: {str(e)}")

    def delete_selected(self):
        if self.admin_only_delete and not AuthManager.is_admin():
            self.show_warning("این عملیات فقط برای مدیر سیستم مجاز است!")
            return

        current_row = self.table.currentRow()
        if current_row == -1:
            self.show_warning("لطفاً یک آیتم را انتخاب کنید!")
            return

        try:
            item_id = self.get_item_id(current_row)
            item_cell = self.table.item(current_row, 1)
            item_name = item_cell.text() if item_cell is not None else str(item_id)

            msg = MessageBox(
                "تأیید حذف",
                f"آیا از حذف '{item_name}' مطمئن هستید؟",
                self,
            )

            if msg.exec():
                result = self.get_service().delete(item_id)
                if isinstance(result, tuple):
                    success, message = result
                    if success:
                        self.load_data()
                        self.log_audit("delete", f"حذف «{item_name}»")
                        self.show_success(message)
                    else:
                        self.show_warning(message)
                else:
                    if result:
                        self.load_data()
                        self.log_audit("delete", f"حذف «{item_name}»")
                        self.show_success("آیتم با موفقیت حذف شد!")
                    else:
                        self.show_warning("امکان حذف این آیتم وجود ندارد!")
        except ValueError as exc:
            self.show_warning(str(exc))
        except Exception as exc:
            self.show_error(f"خطا در حذف: {str(exc)}")

    def show_success(self, text):
        InfoBar.success(
            title="موفق",
            content=text,
            orient=Qt.Orientation.Horizontal,
            isClosable=True,
            position=InfoBarPosition.TOP_RIGHT,
            duration=2000,
            parent=self,
        )

    def show_warning(self, text):
        InfoBar.warning(
            title="هشدار",
            content=text,
            orient=Qt.Orientation.Horizontal,
            isClosable=True,
            position=InfoBarPosition.TOP_RIGHT,
            duration=2000,
            parent=self,
        )

    def show_error(self, text):
        InfoBar.error(
            title="خطا",
            content=text,
            orient=Qt.Orientation.Horizontal,
            isClosable=True,
            position=InfoBarPosition.TOP_RIGHT,
            duration=3000,
            parent=self,
        )
