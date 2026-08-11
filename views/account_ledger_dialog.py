from PyQt6.QtWidgets import QDialog, QVBoxLayout, QHBoxLayout, QApplication
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont, QKeySequence, QShortcut
from qfluentwidgets import TableWidget, TitleLabel, setFont, CaptionLabel, PushButton, FluentIcon

from utils.table_helpers import create_text_item, create_number_item, create_center_item, setup_rtl_table, configure_table_sizing
from utils.helpers import format_price
from utils.theme_helper import apply_dialog_theme
from services.account_service import AccountService


class AccountLedgerDialog(QDialog):
    """گردش حساب (دفتر حساب) - تاریخچهٔ کامل و قابل‌ردیابی هر تغییر موجودی."""

    TYPE_LABELS = {
        "invoice_payment": "تسویهٔ فاکتور",
        "invoice_reversal": "خنثی‌سازی تسویه",
        "cheque_cleared": "وصول چک",
        "manual_adjustment": "اصلاح دستی",
        "adjustment": "اصلاح",
    }

    def __init__(self, parent=None, account=None):
        super().__init__(parent)
        self.account = account
        self.setWindowTitle(f"گردش حساب: {account['name']}")
        screen = QApplication.primaryScreen()
        if screen:
            g = screen.availableGeometry()
            self.resize(min(720, int(g.width()*0.85)), min(520, int(g.height()*0.8)))
        else:
            self.resize(700, 500)
        self.setModal(True)
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        apply_dialog_theme(self)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(12)

        title = TitleLabel(f"گردش حساب «{account['name']}»")
        setFont(title, 14, QFont.Weight.Bold)
        layout.addWidget(title)

        subtitle = CaptionLabel(f"موجودی فعلی: {format_price(account['balance'])} تومان")
        layout.addWidget(subtitle)

        self.table = TableWidget()
        self.table.setColumnCount(5)
        self.table.setHorizontalHeaderLabels(
            ["تاریخ ثبت", "نوع", "مبلغ", "موجودی بعد از تراکنش", "شرح"]
        )
        self.table.setEditTriggers(TableWidget.EditTrigger.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        setup_rtl_table(self.table)
        configure_table_sizing(self.table, column_widths=[100, 85, 110, 115, 140], stretch_columns=[4])
        layout.addWidget(self.table, 1)

        btn_row = QHBoxLayout()
        btn_row.setAlignment(Qt.AlignmentFlag.AlignLeft)
        btn_close = PushButton("❌ بستن")
        btn_close.clicked.connect(self.accept)
        btn_row.addWidget(btn_close)
        btn_row.addStretch()
        layout.addLayout(btn_row)

        QShortcut(QKeySequence(Qt.Key.Key_Escape), self, activated=self.reject)
        QShortcut(QKeySequence(Qt.Key.Key_Return), self, activated=self.accept)
        QShortcut(QKeySequence(Qt.Key.Key_Enter), self, activated=self.accept)

        self.load_data()

    def load_data(self):
        entries = AccountService.get_ledger(self.account["id"])
        self.table.setRowCount(0)
        for row, entry in enumerate(entries):
            self.table.insertRow(row)
            self.table.setItem(row, 0, create_text_item(entry["created_at"]))
            self.table.setItem(
                row,
                1,
                create_center_item(self.TYPE_LABELS.get(entry["type"], entry["type"] or "-")),
            )

            amount_text = f"{'+' if entry['amount'] >= 0 else ''}{format_price(entry['amount'])}"
            amount_item = create_number_item(amount_text)
            if entry["amount"] < 0:
                amount_item.setForeground(Qt.GlobalColor.red)
            else:
                amount_item.setForeground(Qt.GlobalColor.darkGreen)
            self.table.setItem(row, 2, amount_item)

            self.table.setItem(row, 3, create_number_item(format_price(entry["balance_after"])))
            self.table.setItem(row, 4, create_text_item(entry["description"] or ""))

        if not entries:
            self.table.setRowCount(1)
            self.table.setSpan(0, 0, 1, 5)
            self.table.setItem(
                0, 0, create_text_item("هنوز هیچ تراکنشی برای این حساب ثبت نشده است.")
            )
