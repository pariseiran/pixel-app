from PyQt6.QtWidgets import QWidget, QVBoxLayout, QTabWidget
from PyQt6.QtCore import Qt

from views.sales import SalesWidget
from views.warehouse import WarehouseWidget
from utils.qt_tab_theme import style_tab_widget


class SalesWarehouseWidget(QWidget):
    """
    ادغام «مدیریت انبار» با «فروش» در یک صفحه (پاسخ به درخواست: «مدیریت
    انبار با مدیریت فروش ادغام بشه ولی مهم‌ترین فاکتورها باشه، چون یه
    فروشگاه دیگه انباری نداره»). تب «فاکتورهای فروش» تب پیش‌فرض/اصلی است
    و تب «موجودی انبار» کنار آن قرار دارد - دو ویجت مستقل بدون تغییر در
    منطق داخلی‌شان، فقط در یک صفحه کنار هم.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("salesWarehouseWidget")
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        self.tabs = QTabWidget()
        self.tabs.setLayoutDirection(Qt.LayoutDirection.RightToLeft)

        self.sales_widget = SalesWidget()
        self.warehouse_widget = WarehouseWidget()

        self.tabs.addTab(self.sales_widget, "فاکتورهای فروش")
        self.tabs.addTab(self.warehouse_widget, "موجودی انبار")
        self.tabs.currentChanged.connect(self._on_tab_changed)
        style_tab_widget(self.tabs)

        layout.addWidget(self.tabs)

    def _on_tab_changed(self, index):
        # داده‌ها را فقط وقتی کاربر واقعاً به آن تب می‌رود تازه می‌کنیم
        if index == 0:
            self.sales_widget.load_data()
        elif index == 1 and hasattr(self.warehouse_widget, "load_data"):
            self.warehouse_widget.load_data()

    def load_data(self):
        self.sales_widget.load_data()
        if hasattr(self.warehouse_widget, "load_data"):
            self.warehouse_widget.load_data()
