from PyQt6.QtWidgets import QHBoxLayout, QVBoxLayout, QTabWidget, QWidget
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont
from qfluentwidgets import (
    CardWidget, BodyLabel, StrongBodyLabel, CaptionLabel, TitleLabel,
    setFont, PushButton, FluentIcon,
)

from .base_widget import BaseWidget
from widgets.cards import create_info_card
from services.finance_service import FinanceService
from utils.helpers import format_price
from views.accounts_page import AccountsPage
from utils.qt_tab_theme import style_tab_widget
from utils.events import events


class FinanceWidget(BaseWidget):
    """ویجت مالی - نسخهٔ قبلی فقط یک کارت خالی (self.add_card()) بود.

    اکنون شامل دو تب است: «خلاصه مالی» (کارت‌های فروش/خرید/سود/مطالبات/
    بدهی + آخرین فاکتورها) و «حساب‌ها» (مدیریت صندوق/حساب بانکی که در
    تصویه حساب فاکتورها استفاده می‌شود).
    """

    def __init__(self, parent=None):
        super().__init__(parent, "مدیریت مالی")
        self.setup_ui()
        # رفرش خودکار: خلاصهٔ مالی به فاکتورها، حساب‌ها و چک‌ها وابسته است
        events.invoice_changed.connect(self.load_data)
        events.account_changed.connect(self.load_data)
        events.cheque_changed.connect(self.load_data)

    def setup_ui(self):
        self.tabs = QTabWidget()
        self.tabs.setLayoutDirection(Qt.LayoutDirection.RightToLeft)

        self.summary_page = QWidget()
        self.summary_layout = QVBoxLayout(self.summary_page)
        self.summary_layout.setContentsMargins(10, 10, 10, 10)
        self.summary_layout.setSpacing(16)

        self.accounts_page = AccountsPage()

        self.tabs.addTab(self.summary_page, "خلاصه مالی")
        self.tabs.addTab(self.accounts_page, "حساب‌ها")
        self.tabs.currentChanged.connect(self._on_tab_changed)
        style_tab_widget(self.tabs)

        self.content_layout.addWidget(self.tabs)

        # ====== دکمهٔ به‌روزرسانی ======
        header_layout = QHBoxLayout()
        header_layout.addStretch()
        btn_refresh = PushButton("🔄 به‌روزرسانی")
        btn_refresh.clicked.connect(self.load_data)
        header_layout.addWidget(btn_refresh)
        self.summary_layout.addLayout(header_layout)

        # ====== کارت‌های خلاصه ======
        self.cards_layout = QHBoxLayout()
        self.cards_layout.setSpacing(16)
        self.summary_layout.addLayout(self.cards_layout)

        second_row = QHBoxLayout()
        second_row.setSpacing(16)
        self.summary_layout.addLayout(second_row)
        self.second_row = second_row

        # ====== آخرین تراکنش‌ها ======
        title = TitleLabel("آخرین فاکتورها")
        setFont(title, 13, QFont.Weight.Bold)
        self.summary_layout.addWidget(title)

        self.transactions_card = CardWidget(self)
        self.transactions_card.setMinimumHeight(220)
        self.transactions_layout = QVBoxLayout(self.transactions_card)
        self.transactions_layout.setSpacing(8)
        self.summary_layout.addWidget(self.transactions_card)

        self.load_data()

    def _on_tab_changed(self, index):
        if index == 1:
            self.accounts_page.load_data()

    def load_data(self):
        # پاک کردن کارت‌های قبلی برای جلوگیری از تکرار در هر بار رفرش
        for layout in (self.cards_layout, self.second_row):
            while layout.count():
                item = layout.takeAt(0)
                if item.widget():
                    item.widget().deleteLater()

        total_sales = FinanceService.get_total_sales()
        total_purchases = FinanceService.get_total_purchases()
        profit = FinanceService.get_gross_profit()
        cash_flow = FinanceService.get_profit()
        receivables = FinanceService.get_receivables()
        payables = FinanceService.get_payables()
        accounts_balance = FinanceService.get_total_account_balance()

        self.cards_layout.addWidget(create_info_card("فروش (نهایی)", f"{format_price(total_sales)} تومان", "💰", "#4CAF50"))
        self.cards_layout.addWidget(create_info_card("خرید (نهایی)", f"{format_price(total_purchases)} تومان", "🛒", "#f44336"))
        self.cards_layout.addWidget(create_info_card("سود ناخالص (بر پایه بهای تمام‌شده)", f"{format_price(profit)} تومان", "📈", "#2196F3"))
        self.cards_layout.addWidget(create_info_card("جریان نقدی (فروش − خرید کل)", f"{format_price(cash_flow)} تومان", "💵", "#607D8B"))
        self.cards_layout.addWidget(create_info_card("موجودی کل حساب‌ها", f"{format_price(accounts_balance)} تومان", "🏦", "#009688"))

        self.second_row.addWidget(create_info_card("مطالبات از مشتریان", f"{format_price(receivables)} تومان", "🧾", "#FF9800"))
        self.second_row.addWidget(create_info_card("بدهی به تامین‌کنندگان", f"{format_price(payables)} تومان", "📄", "#9C27B0"))

        # پاک‌سازی لیست تراکنش‌ها
        while self.transactions_layout.count():
            item = self.transactions_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        transactions = FinanceService.get_recent_transactions(limit=8)
        if not transactions:
            empty_label = BodyLabel("هنوز هیچ فاکتوری ثبت نشده است.")
            setFont(empty_label, 10)
            self.transactions_layout.addWidget(empty_label)
            return

        payment_labels = {"cash": "نقد", "cheque": "چک", "transfer": "انتقال/کارت", "credit": "نسیه"}

        for tx in transactions:
            row = QHBoxLayout()
            is_purchase = tx["type"] == "purchase"
            sign = "-" if is_purchase else "+"
            color = "#f44336" if is_purchase else "#4CAF50"
            type_label = "خرید" if is_purchase else "فروش"

            code_label = BodyLabel(tx["code"])
            setFont(code_label, 10)
            row.addWidget(code_label)

            name_label = BodyLabel(f"{type_label} - {tx['person_name']} ({payment_labels.get(tx.get('payment_type'), '-')})")
            setFont(name_label, 10)
            row.addWidget(name_label)

            row.addStretch()

            amount_label = StrongBodyLabel(f"{sign}{format_price(tx['amount'])} تومان")
            setFont(amount_label, 10)
            amount_label.setStyleSheet(f"color: {color};")
            row.addWidget(amount_label)

            date_label = CaptionLabel(tx["date"])
            setFont(date_label, 9)
            row.addWidget(date_label)

            self.transactions_layout.addLayout(row)
