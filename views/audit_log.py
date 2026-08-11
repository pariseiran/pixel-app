from PyQt6.QtWidgets import QHBoxLayout
from PyQt6.QtCore import Qt
from qfluentwidgets import TableWidget, PushButton, FluentIcon, setFont, ComboBox, BodyLabel

from .base_widget import BaseWidget
from utils.table_helpers import create_text_item, create_center_item, setup_rtl_table, configure_table_sizing
from services.audit_service import AuditService
from database.models import User
from utils.events import events


class AuditLogWidget(BaseWidget):
    """
    گزارش تغییرات کاربران - فقط برای مدیر سیستم قابل مشاهده است (از
    main_window.py کنترل می‌شود). پاسخ به درخواست: «مدیر سیستم گزارش تمام
    تغییراتی که کاربر عادی با سیستم داده رو ببینه».
    """

    def __init__(self, parent=None):
        super().__init__(parent, "گزارش تغییرات کاربران")
        self.setup_ui()
        # رفرش خودکار: با هر عملیاتی که یک رکورد جدید به گزارش تغییرات اضافه می‌کند
        for signal in (events.person_changed, events.product_changed, events.category_changed,
                       events.invoice_changed, events.account_changed, events.cheque_changed,
                       events.user_changed):
            signal.connect(self.load_data)

    def setup_ui(self):
        toolbar = QHBoxLayout()
        toolbar.setAlignment(Qt.AlignmentFlag.AlignRight)

        lbl = BodyLabel("کاربر:")
        setFont(lbl, 11)
        toolbar.addWidget(lbl)

        self.user_filter = ComboBox()
        self.user_filter.addItem("همه کاربران", userData=None)
        for u in User.get_all():
            self.user_filter.addItem(u.username, userData=u.username)
        self.user_filter.currentIndexChanged.connect(self.load_data)
        self.user_filter.setFixedWidth(180)
        toolbar.addWidget(self.user_filter)

        toolbar.addStretch()

        btn_refresh = PushButton("🔄 به‌روزرسانی")
        btn_refresh.clicked.connect(self.load_data)
        toolbar.addWidget(btn_refresh)

        self.content_layout.addLayout(toolbar)

        self.table = TableWidget()
        self.table.setColumnCount(5)
        self.table.setHorizontalHeaderLabels(["زمان", "کاربر", "نوع عملیات", "بخش", "جزئیات"])
        widths = [150, 120, 100, 130, 400]
        for i, w in enumerate(widths):
            self.table.setColumnWidth(i, w)
        self.table.setEditTriggers(TableWidget.EditTrigger.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        setup_rtl_table(self.table)
        configure_table_sizing(self.table)
        self.content_layout.addWidget(self.table)

        self.load_data()

    def load_data(self):
        username = self.user_filter.currentData() if hasattr(self, "user_filter") else None
        logs = AuditService.get_all(limit=500, username=username)
        self.table.setRowCount(0)
        for row, log in enumerate(logs):
            self.table.insertRow(row)
            self.table.setItem(row, 0, create_center_item(log["created_at"]))
            self.table.setItem(row, 1, create_text_item(log["username"]))
            self.table.setItem(row, 2, create_center_item(AuditService.ACTION_LABELS.get(log["action"], log["action"])))
            self.table.setItem(row, 3, create_text_item(log["entity"]))
            self.table.setItem(row, 4, create_text_item(log["details"]))
