from PyQt6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QKeySequence, QShortcut
from qfluentwidgets import TableWidget, PushButton, FluentIcon, InfoBar, InfoBarPosition, MessageBox

from utils.table_helpers import create_text_item, create_number_item, create_center_item, setup_rtl_table, configure_table_sizing
from utils.helpers import format_price
from services.account_service import AccountService
from views.accounts_dialog import AccountDialog
from views.account_ledger_dialog import AccountLedgerDialog
from utils.events import events


class AccountsPage(QWidget):
    """مدیریت حساب‌های نقدی/بانکی فروشگاه - تب «حساب‌ها» در صفحه‌ی مالی."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self._shown_once = False
        self.setup_ui()
        self.load_data()
        events.account_changed.connect(self.load_data)
        QShortcut(QKeySequence("F5"), self, activated=self.load_data)
        QShortcut(QKeySequence("Ctrl+N"), self, activated=self.add_account)
        QShortcut(QKeySequence(Qt.Key.Key_Delete), self, activated=self.delete_account)
        QShortcut(QKeySequence("F2"), self, activated=self.edit_account)

    def showEvent(self, event):
        super().showEvent(event)
        if self._shown_once:
            self.load_data()
        self._shown_once = True

    def setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(12)

        toolbar = QHBoxLayout()
        toolbar.setAlignment(Qt.AlignmentFlag.AlignRight)

        btn_add = PushButton("➕ حساب جدید")
        btn_add.clicked.connect(self.add_account)
        toolbar.addWidget(btn_add)

        btn_edit = PushButton("✏️ ویرایش")
        btn_edit.clicked.connect(self.edit_account)
        toolbar.addWidget(btn_edit)

        btn_delete = PushButton("🗑️ حذف")
        btn_delete.clicked.connect(self.delete_account)
        toolbar.addWidget(btn_delete)

        btn_ledger = PushButton("📜 گردش حساب")
        btn_ledger.clicked.connect(self.view_ledger)
        toolbar.addWidget(btn_ledger)

        toolbar.addStretch()
        layout.addLayout(toolbar)

        self.table = TableWidget()
        self.table.setColumnCount(4)
        self.table.setHorizontalHeaderLabels(["نام حساب", "نوع", "موجودی فعلی", "توضیحات"])
        self.table.setEditTriggers(TableWidget.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(TableWidget.SelectionBehavior.SelectRows)
        self.table.setAlternatingRowColors(True)
        setup_rtl_table(self.table)
        configure_table_sizing(self.table, column_widths=[130, 95, 115, 140], stretch_columns=[0])
        layout.addWidget(self.table, 1)

    def load_data(self):
        self.table.setRowCount(0)
        accounts = AccountService.get_all()
        for row, acc in enumerate(accounts):
            self.table.insertRow(row)
            self.table.setItem(row, 0, create_text_item(acc["name"]))
            self.table.setItem(row, 1, create_center_item(AccountService.TYPE_LABELS.get(acc["type"], acc["type"])))
            self.table.setItem(row, 2, create_number_item(f"{format_price(acc['balance'])} تومان"))
            self.table.setItem(row, 3, create_text_item(acc["description"] or ""))
        self._accounts = accounts

    def _warn(self, text):
        InfoBar.warning(title="هشدار", content=text, orient=Qt.Orientation.Horizontal,
                         isClosable=True, position=InfoBarPosition.TOP_RIGHT, duration=2200, parent=self)

    def _selected_account(self):
        row = self.table.currentRow()
        if row == -1 or row >= len(self._accounts):
            self._warn("لطفاً یک حساب را انتخاب کنید!")
            return None
        return self._accounts[row]

    def add_account(self):
        try:
            dialog = AccountDialog(self)
            if dialog.exec():
                self.load_data()
        except Exception as e:
            self._warn(f"خطا در افزودن حساب: {str(e)}")

    def edit_account(self):
        account = self._selected_account()
        if not account:
            return
        try:
            dialog = AccountDialog(self, account=account)
            if dialog.exec():
                self.load_data()
        except Exception as e:
            self._warn(f"خطا در ویرایش حساب: {str(e)}")

    def delete_account(self):
        account = self._selected_account()
        if not account:
            return
        try:
            msg = MessageBox("تأیید حذف", f"آیا از حذف حساب '{account['name']}' مطمئن هستید؟", self)
            if msg.exec():
                ok, message = AccountService.delete(account["id"])
                if ok:
                    self.load_data()
                else:
                    self._warn(message)
        except Exception as e:
            self._warn(f"خطا در حذف حساب: {str(e)}")

    def view_ledger(self):
        account = self._selected_account()
        if not account:
            return
        try:
            dialog = AccountLedgerDialog(self, account=account)
            dialog.exec()
        except Exception as e:
            self._warn(f"خطا در نمایش گردش حساب: {str(e)}")
