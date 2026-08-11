from PyQt6.QtWidgets import QHBoxLayout, QVBoxLayout, QHeaderView
from PyQt6.QtGui import QFont
from qfluentwidgets import TitleLabel, TableWidget, PushButton, FluentIcon, setFont, BodyLabel

from .base_widget import BaseWidget
from services.report_service import ReportService
from utils.table_helpers import create_text_item, create_number_item, create_center_item, setup_rtl_table, configure_table_sizing
from utils.helpers import format_price
from utils.events import events
from utils.constants import PAYMENT_LABELS_SHORT
import jdatetime


class ReportsWidget(BaseWidget):
    """گزارش‌های ساده مخصوص مغازه کوچک."""

    def __init__(self, parent=None):
        super().__init__(parent, "گزارشات")
        from PyQt6.QtCore import Qt
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.setup_ui()
        events.invoice_changed.connect(self.load_data)
        events.product_changed.connect(self.load_data)

    def setup_ui(self):
        header_layout = QHBoxLayout()
        header_layout.addStretch()
        btn_refresh = PushButton("🔄 به‌روزرسانی")
        btn_refresh.clicked.connect(self.load_data)
        header_layout.addWidget(btn_refresh)
        self.content_layout.addLayout(header_layout)

        self.daily_summary = BodyLabel("")
        setFont(self.daily_summary, 12, QFont.Weight.Bold)
        from PyQt6.QtCore import Qt as _Qt
        self.daily_summary.setAlignment(_Qt.AlignmentFlag.AlignRight | _Qt.AlignmentFlag.AlignVCenter)
        self.content_layout.addWidget(self.daily_summary)

        self.daily_table = self._add_report_table(
            "فروش امروز",
            ["شماره", "مشتری", "مبلغ نهایی", "پرداخت‌شده", "مانده", "نوع پرداخت"],
            [100, 160, 110, 110, 100, 100],
        )
        self.debtors_table = self._add_report_table(
            "بدهکاران (مشتریان با مانده)",
            ["نام مشتری", "تعداد فاکتور", "مانده بدهی"],
            [200, 120, 140],
        )
        self.low_stock_table = self._add_report_table(
            "کالاهای نزدیک به اتمام",
            ["کد", "نام کالا", "موجودی", "حداقل"],
            [60, 200, 100, 100],
        )
        self.top_products_table = self._add_report_table(
            "پرفروش‌ترین کالاها",
            ["کد", "نام کالا", "تعداد", "جمع مبلغ"],
            [60, 200, 100, 130],
        )
        self.load_data()

    def _add_report_table(self, title_text, headers, widths):
        title = TitleLabel(title_text)
        setFont(title, 13, QFont.Weight.Bold)
        self.content_layout.addWidget(title)
        table = TableWidget()
        table.setColumnCount(len(headers))
        table.setHorizontalHeaderLabels(headers)
        setup_rtl_table(table)
        configure_table_sizing(table, column_widths=widths, stretch_columns=[1])
        table.setAlternatingRowColors(True)
        table.setEditTriggers(TableWidget.EditTrigger.NoEditTriggers)
        table.setMinimumHeight(140)
        table.setMaximumHeight(220)
        self.content_layout.addWidget(table)
        return table

    def load_data(self):
        today = jdatetime.date.today().strftime("%Y/%m/%d")
        daily = ReportService.daily_sales(today)
        self.daily_summary.setText(
            f"فروش {daily['date']}: {daily['count']} فاکتور | "
            f"جمع {format_price(daily['total'])} تومان | "
            f"دریافت‌شده {format_price(daily['paid'])} تومان"
        )
        self.daily_table.setRowCount(0)
        for row, item in enumerate(daily["items"]):
            self.daily_table.insertRow(row)
            self.daily_table.setItem(row, 0, create_center_item(item["code"]))
            self.daily_table.setItem(row, 1, create_text_item(item["customer_name"]))
            self.daily_table.setItem(row, 2, create_number_item(format_price(item["final_amount"])))
            self.daily_table.setItem(row, 3, create_number_item(format_price(item["paid_amount"])))
            self.daily_table.setItem(row, 4, create_number_item(format_price(item["remaining"])))
            pay = PAYMENT_LABELS_SHORT.get(item["payment_type"], item["payment_type"] or "-")
            self.daily_table.setItem(row, 5, create_center_item(pay))

        debtors = ReportService.debtors()
        self.debtors_table.setRowCount(0)
        for row, d in enumerate(debtors):
            self.debtors_table.insertRow(row)
            self.debtors_table.setItem(row, 0, create_text_item(d["name"]))
            self.debtors_table.setItem(row, 1, create_number_item(d["invoice_count"]))
            self.debtors_table.setItem(row, 2, create_number_item(format_price(d["debt"])))

        low_stock = ReportService.low_stock_products()
        self.low_stock_table.setRowCount(0)
        for row, product in enumerate(low_stock):
            self.low_stock_table.insertRow(row)
            self.low_stock_table.setItem(row, 0, create_center_item(product.id))
            self.low_stock_table.setItem(row, 1, create_text_item(product.name))
            self.low_stock_table.setItem(row, 2, create_number_item(product.stock))
            self.low_stock_table.setItem(row, 3, create_number_item(product.min_stock))

        top_products = ReportService.top_selling_products(limit=10)
        self.top_products_table.setRowCount(0)
        for row, item in enumerate(top_products):
            self.top_products_table.insertRow(row)
            self.top_products_table.setItem(row, 0, create_center_item(item["product_id"]))
            self.top_products_table.setItem(row, 1, create_text_item(item["product_name"]))
            self.top_products_table.setItem(row, 2, create_number_item(item["total_qty"]))
            self.top_products_table.setItem(row, 3, create_number_item(format_price(item["total_amount"])))
