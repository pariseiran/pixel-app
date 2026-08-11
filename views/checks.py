from PyQt6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QTabWidget
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont, QKeySequence, QShortcut
from qfluentwidgets import (
    TitleLabel, TableWidget, PushButton, FluentIcon, setFont, InfoBar, InfoBarPosition, MessageBox,
)

from utils.table_helpers import create_text_item, create_number_item, create_center_item, setup_rtl_table, configure_table_sizing
from utils.helpers import format_price
from services.cheque_service import ChequeService
from services.audit_service import AuditService
from auth import AuthManager
from views.checks_dialog import ChequeDialog
from utils.qt_tab_theme import style_tab_widget
from utils.events import events


class ChequeTablePage(QWidget):
    """یک تب از صفحه‌ی چک‌ها (یا چک‌های دریافتی یا چک‌های صادره)."""

    HEADERS = ["شناسه", "طرف حساب", "مبلغ", "سررسید", "شماره چک", "بانک", "وضعیت"]
    WIDTHS = [48, 135, 110, 85, 95, 95, 90]

    def __init__(self, direction, parent=None):
        super().__init__(parent)
        self.direction = direction
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self._shown_once = False
        self.setup_ui()
        self.load_data()
        events.cheque_changed.connect(self.load_data)
        QShortcut(QKeySequence("F5"), self, activated=self.load_data)
        QShortcut(QKeySequence("Ctrl+N"), self, activated=self.add_cheque)
        QShortcut(QKeySequence(Qt.Key.Key_Delete), self, activated=self.delete_cheque)

    def showEvent(self, event):
        super().showEvent(event)
        if getattr(self, "_shown_once", False):
            self.load_data()
        self._shown_once = True

    def setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(12)
        layout.setContentsMargins(15, 15, 15, 15)

        toolbar = QHBoxLayout()
        toolbar.setAlignment(Qt.AlignmentFlag.AlignRight)

        btn_add = PushButton("➕ ثبت چک جدید")
        btn_add.clicked.connect(self.add_cheque)
        toolbar.addWidget(btn_add)

        btn_pass = PushButton("✅ وصول شد")
        btn_pass.clicked.connect(lambda: self.change_status("passed"))
        toolbar.addWidget(btn_pass)

        btn_bounce = PushButton("❌ برگشت خورد")
        btn_bounce.clicked.connect(lambda: self.change_status("bounced"))
        toolbar.addWidget(btn_bounce)

        btn_cancel = PushButton("🚫 لغو چک")
        btn_cancel.clicked.connect(lambda: self.change_status("canceled"))
        toolbar.addWidget(btn_cancel)

        btn_delete = PushButton("🗑️ حذف")
        btn_delete.clicked.connect(self.delete_cheque)
        toolbar.addWidget(btn_delete)

        toolbar.addStretch()

        btn_refresh = PushButton("🔄 به‌روزرسانی")
        btn_refresh.clicked.connect(self.load_data)
        toolbar.addWidget(btn_refresh)

        layout.addLayout(toolbar)

        self.table = TableWidget()
        self.table.setColumnCount(len(self.HEADERS))
        self.table.setHorizontalHeaderLabels(self.HEADERS)
        self.table.setSelectionBehavior(TableWidget.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(TableWidget.SelectionMode.SingleSelection)
        self.table.setEditTriggers(TableWidget.EditTrigger.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        setup_rtl_table(self.table)
        configure_table_sizing(self.table, column_widths=self.WIDTHS, stretch_columns=[1])
        layout.addWidget(self.table, 1)

    def load_data(self):
        self.table.setRowCount(0)
        cheques = ChequeService.get_all(direction=self.direction)
        for row, c in enumerate(cheques):
            self.table.insertRow(row)
            self.table.setItem(row, 0, create_center_item(c["id"]))
            self.table.setItem(row, 1, create_text_item(c["person_name"]))
            self.table.setItem(row, 2, create_number_item(format_price(c["amount"])))
            self.table.setItem(row, 3, create_center_item(c["due_date"]))
            self.table.setItem(row, 4, create_center_item(c["cheque_number"]))
            self.table.setItem(row, 5, create_text_item(c["bank_name"]))

            status_item = create_center_item(ChequeService.STATUS_LABELS.get(c["status"], c["status"]))
            color_map = {"passed": Qt.GlobalColor.green, "bounced": Qt.GlobalColor.red, "canceled": Qt.GlobalColor.gray}
            if c["status"] in color_map:
                status_item.setBackground(color_map[c["status"]])
                status_item.setForeground(Qt.GlobalColor.white)
            self.table.setItem(row, 6, status_item)

        if not cheques:
            self._warn("چکی ثبت نشده است.")

    def _warn(self, text):
        InfoBar.warning(title="هشدار", content=text, orient=Qt.Orientation.Horizontal,
                         isClosable=True, position=InfoBarPosition.TOP_RIGHT, duration=2200, parent=self)

    def _success(self, text):
        InfoBar.success(title="موفق", content=text, orient=Qt.Orientation.Horizontal,
                         isClosable=True, position=InfoBarPosition.TOP_RIGHT, duration=2200, parent=self)

    def _selected_id(self):
        row = self.table.currentRow()
        if row == -1:
            self._warn("لطفاً یک چک را انتخاب کنید!")
            return None
        return int(self.table.item(row, 0).text())

    def add_cheque(self):
        dialog = ChequeDialog(self, direction=self.direction)
        if dialog.exec():
            self.load_data()
            self._success("چک با موفقیت ثبت شد!")

    def change_status(self, new_status):
        cheque_id = self._selected_id()
        if cheque_id is None:
            return
        ok, message = ChequeService.update_status(cheque_id, new_status)
        if ok:
            AuditService.log(AuthManager.get_current_user(), "status_change", "چک",
                              f"تغییر وضعیت چک #{cheque_id} به {ChequeService.STATUS_LABELS.get(new_status, new_status)}")
            self.load_data()
            self._success(message)
        else:
            self._warn(message)

    def delete_cheque(self):
        cheque_id = self._selected_id()
        if cheque_id is None:
            return
        msg = MessageBox("تأیید حذف", "آیا از حذف این چک مطمئن هستید؟", self)
        if msg.exec():
            ok, message = ChequeService.delete(cheque_id)
            if ok:
                AuditService.log(AuthManager.get_current_user(), "delete", "چک", f"حذف چک #{cheque_id}")
                self.load_data()
                self._success(message)
            else:
                self._warn(message)


class ChecksWidget(QWidget):
    """صفحه‌ی مدیریت چک‌ها - شامل دو تب «دریافتی» و «صادره»."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("checksWidget")
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(15)

        title = TitleLabel("مدیریت چک‌ها")
        setFont(title, 16, QFont.Weight.Bold)
        layout.addWidget(title)

        self.tabs = QTabWidget()
        self.tabs.setLayoutDirection(Qt.LayoutDirection.RightToLeft)

        self.received_page = ChequeTablePage("received")
        self.issued_page = ChequeTablePage("issued")

        self.tabs.addTab(self.received_page, "چک‌های دریافتی (از مشتری)")
        self.tabs.addTab(self.issued_page, "چک‌های صادره (به تامین‌کننده)")
        style_tab_widget(self.tabs)

        layout.addWidget(self.tabs)

    def load_data(self):
        self.received_page.load_data()
        self.issued_page.load_data()
