from PyQt6.QtWidgets import (
    QHBoxLayout, QVBoxLayout, QTableWidgetItem, QHeaderView,
    QLabel, QLineEdit, QComboBox, QWidget, QDialog, QGridLayout, QApplication
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont
from qfluentwidgets import (
    TableWidget, PushButton, FluentIcon, 
    InfoBar, InfoBarPosition, BodyLabel, setFont, 
    LineEdit, CardWidget, PrimaryPushButton
)

from widgets.base_dialog import BaseDialog
from database.models import Invoice, InvoiceItem, Person, Product
from services.person_service import PersonService
from services.product_service import ProductService
from services.invoice_service import InvoiceService
from services.invoice_calculator import InvoiceCalculator
from services.account_service import AccountService
from services.finance_service import FinanceService
from services.cheque_service import ChequeService
from auth import AuthManager
from utils.helpers import format_price, attach_live_price_formatting, to_number
from utils.theme_helper import apply_dialog_theme
from PyQt6.QtGui import QKeySequence, QShortcut
from utils.table_helpers import create_text_item, create_number_item, create_center_item, setup_table, configure_table_sizing
from views.persons_dialog import PersonDialog
import jdatetime


class SelectCustomerDialog(QDialog):
    """دیالوگ انتخاب طرف حساب فاکتور.

    با person_type='customer' برای انتخاب مشتری (فاکتور فروش) و با
    person_type='supplier' برای انتخاب تامین‌کننده (فاکتور خرید) استفاده
    می‌شود. پیش‌تر این دیالوگ فقط مخصوص مشتری بود و برای ماژول خرید باید
    از نو (با کدی کاملاً تکراری) نوشته می‌شد؛ اکنون یک نسخه با پارامتر
    person_type هر دو حالت را پوشش می‌دهد.
    """

    def __init__(self, parent=None, person_type="customer"):
        super().__init__(parent)
        self.person_type = person_type
        is_supplier = person_type == "supplier"
        self._label = "تامین‌کننده" if is_supplier else "مشتری"

        self.setWindowTitle(f"انتخاب {self._label}")
        self.resize(520, 400)
        self.setModal(True)
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        apply_dialog_theme(self)
        self.selected_customer = None
        self._initializing = True
        
        self.setup_ui()
        self.load_customers()
        self.search_input.setFocus()
        QShortcut(QKeySequence(Qt.Key.Key_Return), self, activated=self.select_customer)
        QShortcut(QKeySequence(Qt.Key.Key_Enter), self, activated=self.select_customer)
        
        self._initializing = False

    def setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(15)
        layout.setContentsMargins(25, 25, 25, 25)

        title = BodyLabel(f"انتخاب {self._label}")
        setFont(title, 18, QFont.Weight.Bold)
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title)

        search_layout = QHBoxLayout()
        search_layout.setAlignment(Qt.AlignmentFlag.AlignRight)

        self.search_input = LineEdit()
        self.search_input.setPlaceholderText(f"جستجوی {self._label}...")
        self.search_input.setFixedWidth(220)
        self.search_input.textChanged.connect(self.filter_customers)
        search_layout.addWidget(self.search_input)

        search_layout.addStretch()

        self.btn_new = PushButton(f"➕ {self._label} جدید")
        self.btn_new.setFixedWidth(140)
        self.btn_new.clicked.connect(self.add_new_customer)
        search_layout.addWidget(self.btn_new)

        layout.addLayout(search_layout)

        self.table = TableWidget()
        self.table.setColumnCount(3)
        self.table.setHorizontalHeaderLabels(["شناسه", "نام", "تلفن"])
        from utils.table_helpers import configure_table_sizing, setup_rtl_table
        setup_rtl_table(self.table)
        configure_table_sizing(
            self.table,
            row_height=30,
            column_widths=[48, 150, 110],
            stretch_columns=[1],
        )
        self.table.setSelectionBehavior(TableWidget.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(TableWidget.SelectionMode.SingleSelection)
        self.table.setEditTriggers(TableWidget.EditTrigger.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.setMinimumHeight(200)
        self.table.itemDoubleClicked.connect(self.select_customer)
        layout.addWidget(self.table)

        btn_layout = QHBoxLayout()
        btn_layout.setAlignment(Qt.AlignmentFlag.AlignRight)

        btn_select = PushButton("✅ انتخاب")
        btn_select.setFixedWidth(110)
        btn_select.clicked.connect(self.select_customer)
        btn_layout.addWidget(btn_select)

        btn_cancel = PushButton("❌ انصراف")
        btn_cancel.setFixedWidth(110)
        btn_cancel.clicked.connect(self.reject)
        btn_layout.addWidget(btn_cancel)

        layout.addLayout(btn_layout)

    def load_customers(self):
        try:
            self.customers = PersonService.get_by_type(self.person_type)
            if not self.customers:
                self.table.setRowCount(0)
                InfoBar.warning(
                    title="هشدار",
                    content=f"هیچ {self._label}ای برای انتخاب وجود ندارد.",
                    orient=Qt.Orientation.Horizontal,
                    isClosable=True,
                    position=InfoBarPosition.TOP,
                    duration=2000,
                    parent=self,
                )
                return
            self.display_customers(self.customers)
        except Exception as e:
            logging.getLogger(__name__).exception("Error loading customers")
            self.customers = []
            self.table.setRowCount(0)

    def display_customers(self, customers):
        self.table.setRowCount(0)
        for row, customer in enumerate(customers):
            self.table.insertRow(row)
            self.table.setItem(row, 0, create_center_item(customer.id))
            self.table.setItem(row, 1, create_text_item(customer.name))
            self.table.setItem(row, 2, create_text_item(customer.phone or ""))

    def filter_customers(self):
        if self._initializing:
            return
        keyword = self.search_input.text().strip()
        if not keyword:
            self.display_customers(self.customers)
            return
        filtered = [p for p in self.customers if keyword in p.name]
        self.display_customers(filtered)

    def add_new_customer(self):
        dialog = PersonDialog(self, default_type=self.person_type)
        if dialog.exec():
            self.load_customers()
            self.search_input.clear()
            InfoBar.success(
                title="موفق",
                content=f"{self._label} جدید اضافه شد!",
                orient=Qt.Orientation.Horizontal,
                isClosable=True,
                position=InfoBarPosition.TOP,
                duration=2000,
                parent=self
            )

    def select_customer(self, item=None):
        row = -1
        if item is not None and hasattr(item, "row"):
            row = item.row()
        if row < 0:
            row = self.table.currentRow()

        if row < 0:
            InfoBar.warning(
                title="هشدار",
                content="لطفاً یک مشتری را انتخاب کنید!",
                orient=Qt.Orientation.Horizontal,
                isClosable=True,
                position=InfoBarPosition.TOP,
                duration=2000,
                parent=self
            )
            return

        try:
            self.table.setCurrentCell(row, 0)
            self.table.selectRow(row)
            customer_id_item = self.table.item(row, 0)
            if customer_id_item is None:
                return
            customer_id = int(customer_id_item.text())
            customer = PersonService.get_by_id(customer_id)
            if customer:
                self.selected_customer = customer
                self.accept()
                return
        except Exception as e:
                logging.getLogger(__name__).exception("Error selecting customer")
        InfoBar.error(
            title="خطا",
            content="خطا در انتخاب مشتری!",
            orient=Qt.Orientation.Horizontal,
            isClosable=True,
            position=InfoBarPosition.TOP,
            duration=2000,
            parent=self
        )


class SelectProductDialog(QDialog):
    """دیالوگ انتخاب کالا.

    price_field مشخص می‌کند کدام قیمت کالا نمایش داده شود: 'sell_price'
    برای فاکتور فروش و 'buy_price' برای فاکتور خرید. پیش‌تر این دیالوگ
    همیشه فقط قیمت فروش را نشان می‌داد که برای خرید نامناسب بود.
    """

    def __init__(self, parent=None, exclude_ids=None, price_field="sell_price"):
        super().__init__(parent)
        self.price_field = price_field
        self.setWindowTitle("انتخاب کالا")
        self.resize(640, 440)
        self.setModal(True)
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        apply_dialog_theme(self)
        self.exclude_ids = exclude_ids or []
        self.selected_product = None
        self._initializing = True
        
        self.setup_ui()
        self.load_products()
        self.search_input.setFocus()
        QShortcut(QKeySequence(Qt.Key.Key_Return), self, activated=self.select_product)
        QShortcut(QKeySequence(Qt.Key.Key_Enter), self, activated=self.select_product)
        
        self._initializing = False

    def setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(15)
        layout.setContentsMargins(25, 25, 25, 25)

        title = BodyLabel("انتخاب کالا")
        setFont(title, 18, QFont.Weight.Bold)
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title)

        search_layout = QHBoxLayout()
        search_layout.setAlignment(Qt.AlignmentFlag.AlignRight)

        self.search_input = LineEdit()
        self.search_input.setPlaceholderText("جستجوی کالا...")
        self.search_input.setFixedWidth(200)
        self.search_input.textChanged.connect(self.filter_products)
        search_layout.addWidget(self.search_input)

        self.category_filter = QComboBox()
        self.category_filter.addItem("همه دسته‌ها", 0)
        self.load_categories_filter()
        self.category_filter.currentIndexChanged.connect(self.filter_products)
        search_layout.addWidget(self.category_filter)

        search_layout.addStretch()

        btn_add_product = PushButton("➕ کالا جدید")
        btn_add_product.setFixedWidth(140)
        btn_add_product.clicked.connect(self.add_new_product)
        search_layout.addWidget(btn_add_product)

        layout.addLayout(search_layout)

        price_header = "قیمت فروش" if self.price_field == "sell_price" else "قیمت خرید"
        self.table = TableWidget()
        self.table.setColumnCount(5)
        self.table.setHorizontalHeaderLabels(["کد", "نام کالا", price_header, "موجودی", "دسته‌بندی"])
        from utils.table_helpers import configure_table_sizing, setup_rtl_table
        setup_rtl_table(self.table)
        configure_table_sizing(
            self.table,
            row_height=30,
            column_widths=[44, 145, 110, 68, 100],
            stretch_columns=[1],
        )
        self.table.setSelectionBehavior(TableWidget.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(TableWidget.SelectionMode.SingleSelection)
        self.table.setEditTriggers(TableWidget.EditTrigger.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.setMinimumHeight(220)
        self.table.itemDoubleClicked.connect(self.select_product)
        layout.addWidget(self.table)

        btn_layout = QHBoxLayout()
        btn_layout.setAlignment(Qt.AlignmentFlag.AlignRight)

        btn_select = PushButton("✅ انتخاب")
        btn_select.setFixedWidth(110)
        btn_select.clicked.connect(self.select_product)
        btn_layout.addWidget(btn_select)

        btn_cancel = PushButton("❌ انصراف")
        btn_cancel.setFixedWidth(110)
        btn_cancel.clicked.connect(self.reject)
        btn_layout.addWidget(btn_cancel)

        layout.addLayout(btn_layout)

    def load_categories_filter(self):
        categories = ProductService.get_categories()
        for cat in categories:
            self.category_filter.addItem(cat.name, cat.id)

    def load_products(self):
        all_products = ProductService.get_all_products()
        self.products = [p for p in all_products if p.id not in self.exclude_ids]
        if not self.products:
            self.table.setRowCount(0)
            InfoBar.warning(
                title="هشدار",
                content="هیچ کالایی برای انتخاب وجود ندارد.",
                orient=Qt.Orientation.Horizontal,
                isClosable=True,
                position=InfoBarPosition.TOP,
                duration=2000,
                parent=self,
            )
            return
        self.display_products(self.products)

    def display_products(self, products):
        self.table.setRowCount(0)
        for row, product in enumerate(products):
            self.table.insertRow(row)
            self.table.setItem(row, 0, create_center_item(product.id))
            self.table.setItem(row, 1, create_text_item(product.name))
            price_value = product.sell_price if self.price_field == "sell_price" else product.buy_price
            self.table.setItem(row, 2, create_number_item(format_price(price_value)))
            self.table.setItem(row, 3, create_number_item(str(product.stock)))
            self.table.setItem(row, 4, create_text_item(product.category_name or ""))

    def filter_products(self):
        if self._initializing:
            return
        keyword = self.search_input.text().strip()
        category_id = self.category_filter.currentData()
        filtered = self.products
        if keyword:
            filtered = [p for p in filtered if keyword in p.name]
        if category_id:
            filtered = [p for p in filtered if p.category_id == category_id]
        self.display_products(filtered)

    def add_new_product(self):
        from views.products_dialog import ProductDialog
        dialog = ProductDialog(self)
        if dialog.exec():
            self.load_products()
            self.search_input.clear()
            self.category_filter.setCurrentIndex(0)
            InfoBar.success(
                title="موفق",
                content="کالا جدید اضافه شد!",
                orient=Qt.Orientation.Horizontal,
                isClosable=True,
                position=InfoBarPosition.TOP,
                duration=2000,
                parent=self
            )

    def select_product(self):
        current_row = self.table.currentRow()
        if current_row == -1:
            InfoBar.warning(
                title="هشدار",
                content="لطفاً یک کالا را انتخاب کنید!",
                orient=Qt.Orientation.Horizontal,
                isClosable=True,
                position=InfoBarPosition.TOP,
                duration=2000,
                parent=self
            )
            return
        product_id = int(self.table.item(current_row, 0).text())
        product = ProductService.get_by_id(product_id)
        if product:
            self.selected_product = product
            self.accept()


class InvoiceDialog(BaseDialog):
    """دیالوگ ثبت/ویرایش فاکتور.

    با invoice_type='sale' برای فروش و invoice_type='purchase' برای خرید
    استفاده می‌شود. این کلاس عمداً به‌جای دو فایل تقریباً یکسان (که پیش‌تر
    باعث می‌شد ماژول خرید مجبور شود ۸۰۰ خط از این فایل را کپی کند) با یک
    پارامتر هر دو حالت را پوشش می‌دهد.
    """

    def __init__(self, parent=None, invoice=None, invoice_type="sale"):
        self.invoice = invoice
        self.invoice_type = invoice.type if invoice else invoice_type
        self.items = []
        self.customer = None
        self._updating = False
        self._initializing = True
        self.invoice_service = InvoiceService()
        self.tax_rate = 0.0
        self.is_purchase = self.invoice_type == "purchase"
        self.person_label = "تامین‌کننده" if self.is_purchase else "مشتری"
        self.price_field = "buy_price" if self.is_purchase else "sell_price"
        
        if invoice:
            title = "ویرایش فاکتور خرید" if self.is_purchase else "ویرایش فاکتور فروش"
        else:
            title = "فاکتور خرید جدید" if self.is_purchase else "فاکتور فروش جدید"
        super().__init__(title, "اطلاعات فاکتور را وارد کنید", parent)
        screen = QApplication.primaryScreen()
        if screen:
            g = screen.availableGeometry()
            self.resize(min(900, int(g.width() * 0.88)), min(720, int(g.height() * 0.88)))
        else:
            self.resize(860, 680)
        
        self.setup_ui()
        self.load_invoice_data()
        self.connect_signals()
        self.on_payment_type_changed()
        
        self._initializing = False

    def setup_ui(self):
        """فرم مینیمال فاکتور: طرف‌حساب خوانا + فروش سریع با کد + تسویه فشرده."""
        if self.main_layout:
            while self.main_layout.count():
                item = self.main_layout.takeAt(0)
                if item.widget():
                    item.widget().deleteLater()
        else:
            self.main_layout = QVBoxLayout(self)

        self.main_layout.setSpacing(10)
        self.main_layout.setContentsMargins(16, 12, 16, 12)

        from utils.jalali_date_combo import setup_jalali_date_combos
        from utils.table_helpers import configure_table_sizing, setup_rtl_table

        # ردیف ۱: طرف‌حساب + تاریخ
        top = QHBoxLayout()
        top.setSpacing(10)

        self.btn_select_customer = PrimaryPushButton(f"👤 انتخاب {self.person_label}")
        self.btn_select_customer.setMinimumWidth(160)
        self.btn_select_customer.setMinimumHeight(36)
        self.btn_select_customer.clicked.connect(self.select_customer)
        top.addWidget(self.btn_select_customer)

        self.customer_label = BodyLabel(f"{self.person_label} انتخاب نشده")
        setFont(self.customer_label, 12, QFont.Weight.Bold)
        self.customer_label.setMinimumWidth(140)
        top.addWidget(self.customer_label, 1)

        self.customer_balance_label = BodyLabel("")
        setFont(self.customer_balance_label, 10)
        top.addWidget(self.customer_balance_label)

        top.addSpacing(12)
        date_lab = BodyLabel("تاریخ")
        setFont(date_lab, 11, QFont.Weight.Bold)
        top.addWidget(date_lab)

        self.year_combo = QComboBox()
        self.month_combo = QComboBox()
        self.day_combo = QComboBox()
        setup_jalali_date_combos(
            self.year_combo, self.month_combo, self.day_combo,
            year_before=5, year_after=5,
        )
        top.addWidget(self.year_combo)
        top.addWidget(self.month_combo)
        top.addWidget(self.day_combo)
        self.main_layout.addLayout(top)

        self.desc_input = LineEdit()
        self.desc_input.setPlaceholderText("توضیحات (اختیاری)")
        self.main_layout.addWidget(self.desc_input)

        # فروش سریع
        quick = QHBoxLayout()
        quick.setSpacing(8)
        quick_lab = BodyLabel("کد کالا")
        setFont(quick_lab, 11, QFont.Weight.Bold)
        quick.addWidget(quick_lab)

        self.quick_code_input = LineEdit()
        self.quick_code_input.setPlaceholderText("کد را بزن → Enter")
        self.quick_code_input.returnPressed.connect(self.add_item_by_code)
        quick.addWidget(self.quick_code_input, 1)

        btn_quick = PrimaryPushButton("➕ افزودن")
        btn_quick.setMinimumWidth(90)
        btn_quick.clicked.connect(self.add_item_by_code)
        quick.addWidget(btn_quick)

        btn_add_item = PushButton("🔍 از لیست…")
        btn_add_item.setMinimumWidth(100)
        btn_add_item.clicked.connect(self.add_item)
        quick.addWidget(btn_add_item)

        btn_remove_item = PushButton("🗑️ حذف سطر")
        btn_remove_item.setMinimumWidth(100)
        btn_remove_item.clicked.connect(self.remove_item)
        quick.addWidget(btn_remove_item)
        self.main_layout.addLayout(quick)

        # جدول
        self.items_table = TableWidget()
        self.items_table.setColumnCount(5)
        self.items_table.setHorizontalHeaderLabels(["کد", "نام کالا", "قیمت", "تعداد", "جمع"])
        setup_rtl_table(self.items_table)
        configure_table_sizing(
            self.items_table,
            row_height=30,
            column_widths=[50, 180, 110, 70, 120],
            stretch_columns=[1],
        )
        self.items_table.setMinimumHeight(200)
        self.items_table.setAlternatingRowColors(True)
        self.items_table.setEditTriggers(
            TableWidget.EditTrigger.DoubleClicked
            | TableWidget.EditTrigger.EditKeyPressed
        )
        self.main_layout.addWidget(self.items_table, 1)

        # خلاصه + تسویه
        bottom = CardWidget(self)
        bg = QGridLayout(bottom)
        bg.setContentsMargins(14, 12, 14, 12)
        bg.setHorizontalSpacing(12)
        bg.setVerticalSpacing(8)

        lab_total = BodyLabel("جمع")
        setFont(lab_total, 11, QFont.Weight.Bold)
        bg.addWidget(lab_total, 0, 0, alignment=Qt.AlignmentFlag.AlignRight)
        self.total_label = BodyLabel("۰ تومان")
        setFont(self.total_label, 12, QFont.Weight.Bold)
        bg.addWidget(self.total_label, 0, 1, alignment=Qt.AlignmentFlag.AlignRight)

        lab_disc = BodyLabel("تخفیف")
        setFont(lab_disc, 11, QFont.Weight.Bold)
        bg.addWidget(lab_disc, 0, 2, alignment=Qt.AlignmentFlag.AlignRight)
        self.discount_input = LineEdit()
        self.discount_input.setPlaceholderText("۰")
        self.discount_input.setText("0")
        self.discount_input.setAlignment(Qt.AlignmentFlag.AlignRight)
        self.discount_input.setFixedWidth(120)
        attach_live_price_formatting(self.discount_input)
        bg.addWidget(self.discount_input, 0, 3)

        lab_tax = BodyLabel("مالیات %")
        setFont(lab_tax, 11, QFont.Weight.Bold)
        bg.addWidget(lab_tax, 1, 0, alignment=Qt.AlignmentFlag.AlignRight)
        self.tax_rate_input = LineEdit()
        self.tax_rate_input.setPlaceholderText("۰")
        self.tax_rate_input.setText(str(int(self.tax_rate * 100)))
        self.tax_rate_input.setAlignment(Qt.AlignmentFlag.AlignRight)
        self.tax_rate_input.setFixedWidth(60)
        bg.addWidget(self.tax_rate_input, 1, 1, alignment=Qt.AlignmentFlag.AlignRight)

        self.tax_amount_label = BodyLabel("۰ تومان")
        setFont(self.tax_amount_label, 11)
        bg.addWidget(self.tax_amount_label, 1, 2, 1, 2, alignment=Qt.AlignmentFlag.AlignRight)

        lab_final = BodyLabel("مبلغ نهایی")
        setFont(lab_final, 12, QFont.Weight.Bold)
        bg.addWidget(lab_final, 2, 0, alignment=Qt.AlignmentFlag.AlignRight)
        self.final_label = BodyLabel("۰ تومان")
        setFont(self.final_label, 15, QFont.Weight.Bold)
        self.final_label.setStyleSheet("color: #4CAF50;")
        bg.addWidget(self.final_label, 2, 1, alignment=Qt.AlignmentFlag.AlignRight)

        if self.invoice:
            status_text = {
                "draft": "پیش‌نویس",
                "final": "نهایی",
                "canceled": "لغو شده",
            }.get(self.invoice.status, self.invoice.status)
            st = BodyLabel(status_text)
            setFont(st, 11, QFont.Weight.Bold)
            if self.invoice.status == "final":
                st.setStyleSheet("color: #4CAF50;")
            elif self.invoice.status == "canceled":
                st.setStyleSheet("color: #f44336;")
            bg.addWidget(st, 2, 2, 1, 2, alignment=Qt.AlignmentFlag.AlignRight)

        lab_pay = BodyLabel("نوع پرداخت")
        setFont(lab_pay, 11, QFont.Weight.Bold)
        bg.addWidget(lab_pay, 3, 0, alignment=Qt.AlignmentFlag.AlignRight)
        self.payment_type_combo = QComboBox()
        self.payment_type_combo.addItem("نقدی (صندوق)", "cash")
        self.payment_type_combo.addItem("کارتخوان (POS)", "pos")
        self.payment_type_combo.addItem("کارت به کارت", "card_to_card")
        self.payment_type_combo.addItem("پایا / پل / ساتنا", "paya")
        self.payment_type_combo.addItem("چک", "cheque")
        self.payment_type_combo.addItem("نسیه (بدون پرداخت)", "credit")
        self.payment_type_combo.setMinimumWidth(180)
        bg.addWidget(self.payment_type_combo, 3, 1)

        lab_acc = BodyLabel("حساب")
        setFont(lab_acc, 11, QFont.Weight.Bold)
        bg.addWidget(lab_acc, 3, 2, alignment=Qt.AlignmentFlag.AlignRight)
        self.account_combo = QComboBox()
        self.account_combo.setMinimumWidth(160)
        self._reload_accounts()
        bg.addWidget(self.account_combo, 3, 3)

        lab_paid = BodyLabel("پرداخت‌شده")
        setFont(lab_paid, 11, QFont.Weight.Bold)
        bg.addWidget(lab_paid, 4, 0, alignment=Qt.AlignmentFlag.AlignRight)
        self.paid_amount_input = LineEdit()
        self.paid_amount_input.setPlaceholderText("۰")
        self.paid_amount_input.setFixedWidth(140)
        attach_live_price_formatting(self.paid_amount_input)
        bg.addWidget(self.paid_amount_input, 4, 1)

        self.remaining_label = BodyLabel("مانده: ۰ تومان")
        setFont(self.remaining_label, 11, QFont.Weight.Bold)
        self.remaining_label.setStyleSheet("color: #FF9800;")
        bg.addWidget(self.remaining_label, 4, 2, 1, 2, alignment=Qt.AlignmentFlag.AlignRight)

        cheque_due_label = BodyLabel("سررسید چک")
        setFont(cheque_due_label, 11, QFont.Weight.Bold)
        bg.addWidget(cheque_due_label, 5, 0, alignment=Qt.AlignmentFlag.AlignRight)

        cheque_date_layout = QHBoxLayout()
        cheque_date_layout.setSpacing(4)
        self.cheque_year_combo = QComboBox()
        self.cheque_month_combo = QComboBox()
        self.cheque_day_combo = QComboBox()
        setup_jalali_date_combos(
            self.cheque_year_combo, self.cheque_month_combo, self.cheque_day_combo,
            year_before=0, year_after=5,
        )
        cheque_date_layout.addWidget(self.cheque_year_combo)
        cheque_date_layout.addWidget(self.cheque_month_combo)
        cheque_date_layout.addWidget(self.cheque_day_combo)
        bg.addLayout(cheque_date_layout, 5, 1)

        cheque_number_label = BodyLabel("شماره چک")
        setFont(cheque_number_label, 11, QFont.Weight.Bold)
        bg.addWidget(cheque_number_label, 5, 2, alignment=Qt.AlignmentFlag.AlignRight)
        self.cheque_number_input = LineEdit()
        self.cheque_number_input.setPlaceholderText("شماره")
        bg.addWidget(self.cheque_number_input, 5, 3)

        bank_name_label = BodyLabel("بانک")
        setFont(bank_name_label, 11, QFont.Weight.Bold)
        bg.addWidget(bank_name_label, 6, 0, alignment=Qt.AlignmentFlag.AlignRight)
        self.bank_name_input = LineEdit()
        self.bank_name_input.setPlaceholderText("نام بانک")
        bg.addWidget(self.bank_name_input, 6, 1)

        self._cheque_widgets = [
            cheque_due_label,
            self.cheque_year_combo, self.cheque_month_combo, self.cheque_day_combo,
            cheque_number_label, self.cheque_number_input,
            bank_name_label, self.bank_name_input,
        ]

        self.main_layout.addWidget(bottom)
        self.add_buttons(self.save_invoice)

    def _reload_accounts(self):
        self.account_combo.clear()
        self.account_combo.addItem("— بدون حساب —", None)
        for acc in AccountService.get_all():
            label = f"{acc['name']} ({AccountService.TYPE_LABELS.get(acc['type'], acc['type'])})"
            self.account_combo.addItem(label, acc["id"])

    def on_payment_type_changed(self):
        payment_type = self.payment_type_combo.currentData()
        is_cheque = payment_type == "cheque"
        is_credit = payment_type == "credit"
        # عملیات بانکی: ترجیح حساب بانکی
        is_bank_op = payment_type in ("pos", "card_to_card", "paya", "transfer", "card")

        for widget in self._cheque_widgets:
            widget.setVisible(is_cheque)

        self.account_combo.setEnabled(not is_credit)
        self.paid_amount_input.setEnabled(not is_credit)

        if is_credit:
            self.paid_amount_input.setText("0")
        elif not self._initializing:
            final_text = self.final_label.text()
            digits = "".join(ch for ch in final_text if ch.isdigit())
            if digits:
                self.paid_amount_input.setText(digits)
            # اگر عملیات بانکی است و حساب انتخاب نشده، اولین حساب بانکی را پیشنهاد بده
            if is_bank_op and self.account_combo.currentData() is None:
                for i in range(self.account_combo.count()):
                    acc_id = self.account_combo.itemData(i)
                    if acc_id is None:
                        continue
                    text = self.account_combo.itemText(i)
                    if "بانک" in text or "bank" in text.lower():
                        self.account_combo.setCurrentIndex(i)
                        break

        self.update_remaining_label()

    def update_remaining_label(self):
        try:
            final_text = self.final_label.text()
            final_amount = int("".join(ch for ch in final_text if ch.isdigit()) or "0")
        except ValueError:
            final_amount = 0
        try:
            paid = to_number(self.paid_amount_input.text())
        except ValueError:
            paid = 0
        remaining = max(0, final_amount - paid)
        self.remaining_label.setText(f"مانده: {format_price(remaining)} تومان")

    def load_invoice_data(self):
        """مرحله ۲: پر کردن داده‌ها"""
        if not self.invoice:
            return
        
        self.items = self.invoice.load_items()

        if self.invoice.customer_id:
            customer = PersonService.get_by_id(self.invoice.customer_id)
            if customer:
                self.customer = customer
                self.customer_label.setText(customer.name)
                self.customer_label.setStyleSheet("color: #4CAF50; font-weight: 600;")
                if hasattr(self, "btn_select_customer"):
                    self.btn_select_customer.setText("تغییر " + self.person_label)
                self._update_customer_balance_label()

        if self.invoice.date:
            from utils.jalali_date_combo import set_jalali_date
            set_jalali_date(
                self.year_combo, self.month_combo, self.day_combo, self.invoice.date
            )

        self.desc_input.setText(self.invoice.description)
        self.discount_input.setText(str(self.invoice.discount))

        for item in self.items:
            self.add_item_to_table(item)
        self.calculate_final()

        # پر کردن بخش تصویه حساب با مقادیر فعلی فاکتور
        pay = self.invoice.payment_type or "cash"
        if pay in ("transfer", "card"):
            pay = "paya"  # داده‌های قدیمی زیر پایا/انتقال نمایش داده شوند
        index = self.payment_type_combo.findData(pay)
        if index >= 0:
            self.payment_type_combo.setCurrentIndex(index)
        if self.invoice.account_id:
            acc_index = self.account_combo.findData(self.invoice.account_id)
            if acc_index >= 0:
                self.account_combo.setCurrentIndex(acc_index)
        self.paid_amount_input.setText(str(self.invoice.paid_amount or 0))

        if self.invoice.payment_type == "cheque":
            try:
                linked = [c for c in ChequeService.get_all() if c["invoice_id"] == self.invoice.id]
                if linked:
                    cheque = linked[0]
                    self.cheque_number_input.setText(cheque.get("cheque_number") or "")
                    self.bank_name_input.setText(cheque.get("bank_name") or "")
                    if cheque.get("due_date"):
                        from utils.jalali_date_combo import set_jalali_date
                        set_jalali_date(
                            self.cheque_year_combo,
                            self.cheque_month_combo,
                            self.cheque_day_combo,
                            cheque["due_date"],
                        )
            except Exception:
                pass
    
    def connect_signals(self):
        """مرحله ۳: اتصال Signalها"""
        self.discount_input.textChanged.connect(self.calculate_final)
        self.tax_rate_input.textChanged.connect(self.calculate_final)
        self.items_table.itemChanged.connect(self.on_item_changed)
        self.items_table.setEditTriggers(TableWidget.EditTrigger.DoubleClicked | 
                                         TableWidget.EditTrigger.EditKeyPressed)
        self.payment_type_combo.currentIndexChanged.connect(self.on_payment_type_changed)
        self.paid_amount_input.textChanged.connect(self.update_remaining_label)
    

    def _update_customer_balance_label(self):
        """نمایش طلب از مشتری یا بدهی به تامین‌کننده روی فرم فاکتور."""
        if not hasattr(self, "customer_balance_label"):
            return
        if not getattr(self, "customer", None):
            self.customer_balance_label.setText("")
            return
        try:
            bal = FinanceService.get_person_balance(
                self.customer.id, as_supplier=self.is_purchase
            )
        except Exception:
            bal = 0
        if bal > 0:
            if self.is_purchase:
                self.customer_balance_label.setText(
                    f"بدهی به این تامین‌کننده: {format_price(bal)} تومان"
                )
            else:
                self.customer_balance_label.setText(
                    f"طلب از این مشتری: {format_price(bal)} تومان"
                )
            self.customer_balance_label.setStyleSheet("color: #E65100;")
        else:
            self.customer_balance_label.setText("مانده: صفر")
            self.customer_balance_label.setStyleSheet("color: #4CAF50;")

    def select_customer(self):
        dialog = SelectCustomerDialog(self, person_type=("supplier" if self.is_purchase else "customer"))
        if dialog.exec():
            self.customer = dialog.selected_customer
            self.customer_label.setText(self.customer.name)
            self.customer_label.setStyleSheet("color: #4CAF50; font-weight: 600;")
            if hasattr(self, "btn_select_customer"):
                self.btn_select_customer.setText("تغییر " + self.person_label)
            if getattr(self.customer, "account_id", None):
                idx = self.account_combo.findData(self.customer.account_id)
                if idx >= 0:
                    self.account_combo.setCurrentIndex(idx)
            self._update_customer_balance_label()
    
    def on_item_changed(self, item):
        if self._initializing or self._updating:
            return

        row = item.row()
        column = item.column()
        if row < 0 or row >= len(self.items):
            return

        item_obj = self.items[row]

        if column == 2:
            # ویرایش قیمت واحد (فروش یا خرید)
            try:
                unit_price = to_number(item.text())
            except (ValueError, TypeError):
                unit_price = item_obj.unit_price
            if unit_price < 0:
                unit_price = 0
            item_obj.unit_price = unit_price
            item_obj.total_price = item_obj.unit_price * item_obj.quantity
            self.add_item_to_table(item_obj)
            self.calculate_final()
        elif column == 3:
            try:
                quantity = int(str(item.text()).replace(",", "").replace("٬", "").strip() or "1")
            except ValueError:
                quantity = 1
            if quantity < 1:
                quantity = 1

            item_obj.quantity = quantity
            item_obj.total_price = item_obj.unit_price * quantity
            self.add_item_to_table(item_obj)
            self.calculate_final()
    

    def add_product_to_invoice(self, product, qty=1):
        """افزودن کالا به فاکتور — مشترک بین دیالوگ و کد سریع."""
        if not product:
            return
        # اگر از قبل هست، تعداد را زیاد کن
        for existing in self.items:
            if existing.product_id == product.id:
                existing.quantity += qty
                existing.total_price = existing.unit_price * existing.quantity
                self.add_item_to_table(existing)
                self.calculate_final()
                if not self.is_purchase:
                    self._warn_stock(product, existing.quantity)
                return

        if not self.is_purchase:
            self._warn_stock(product, qty)

        unit_price = product.buy_price if self.is_purchase else product.sell_price
        item = InvoiceItem(
            product_id=product.id,
            product_name=product.name,
            quantity=qty,
            unit_price=unit_price,
            total_price=unit_price * qty,
        )
        self.items.append(item)
        self.add_item_to_table(item)
        self.calculate_final()

    def _warn_stock(self, product, needed_qty):
        if product.stock < needed_qty:
            InfoBar.error(
                title="موجودی ناکافی",
                content=f"«{product.name}» موجودی {product.stock} — درخواستی {needed_qty}",
                orient=Qt.Orientation.Horizontal,
                isClosable=True,
                position=InfoBarPosition.TOP,
                duration=3500,
                parent=self,
            )
        elif product.stock <= product.min_stock:
            InfoBar.warning(
                title="موجودی کم",
                content=f"«{product.name}» موجودی {product.stock} (حداقل {product.min_stock})",
                orient=Qt.Orientation.Horizontal,
                isClosable=True,
                position=InfoBarPosition.TOP,
                duration=3000,
                parent=self,
            )

    def add_item_by_code(self):
        """فروش سریع با کد کالا (جایگزین بارکد)."""
        text = (self.quick_code_input.text() or "").strip()
        if not text:
            return
        try:
            code = int(text)
        except ValueError:
            InfoBar.warning(
                title="کد نامعتبر",
                content="کد کالا باید عدد باشد (مثل ۱ یا ۱۲).",
                orient=Qt.Orientation.Horizontal,
                isClosable=True,
                position=InfoBarPosition.TOP,
                duration=2500,
                parent=self,
            )
            self.quick_code_input.selectAll()
            return
        product = ProductService.get_by_id(code)
        if not product:
            InfoBar.error(
                title="پیدا نشد",
                content=f"کالایی با کد {code} ثبت نشده است.",
                orient=Qt.Orientation.Horizontal,
                isClosable=True,
                position=InfoBarPosition.TOP,
                duration=2500,
                parent=self,
            )
            self.quick_code_input.selectAll()
            return
        self.add_product_to_invoice(product, qty=1)
        self.quick_code_input.clear()
        self.quick_code_input.setFocus()

    def add_item(self):
        existing_ids = [item.product_id for item in self.items]
        dialog = SelectProductDialog(self, exclude_ids=existing_ids, price_field=self.price_field)
        if dialog.exec():
            product = dialog.selected_product
            if product:
                self.add_product_to_invoice(product, qty=1)
    
    def add_item_to_table(self, item):
        """
        نکته‌ی مهم: setItem روی سلولی که کاربر ویرایش کرده (مثلاً تعداد)
        خودش دوباره سیگنال itemChanged را فعال می‌کند. قبلاً این باعث
        بازگشت بی‌نهایت می‌شد: on_item_changed -> add_item_to_table ->
        setItem -> itemChanged -> on_item_changed -> ... تا
        RecursionError. با بلاک‌کردن سیگنال‌های جدول در حین بازنویسی
        سطر، این حلقه کاملاً قطع می‌شود - صرف‌نظر از این‌که چه کسی این
        متد را صدا زده است.
        """
        row = self.items.index(item)
        self.items_table.blockSignals(True)
        try:
            self.items_table.setRowCount(len(self.items))
            id_item = create_center_item(item.product_id)
            id_item.setFlags(id_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            name_item = create_text_item(item.product_name)
            name_item.setFlags(name_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            price_item = create_number_item(format_price(item.unit_price))
            price_item.setFlags(price_item.flags() | Qt.ItemFlag.ItemIsEditable)
            qty_item = create_number_item(str(item.quantity))
            qty_item.setFlags(qty_item.flags() | Qt.ItemFlag.ItemIsEditable)
            total_item = create_number_item(format_price(item.total_price))
            total_item.setFlags(total_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.items_table.setItem(row, 0, id_item)
            self.items_table.setItem(row, 1, name_item)
            self.items_table.setItem(row, 2, price_item)
            self.items_table.setItem(row, 3, qty_item)
            self.items_table.setItem(row, 4, total_item)
        finally:
            self.items_table.blockSignals(False)

    def remove_item(self):
        current_row = self.items_table.currentRow()
        if current_row == -1:
            InfoBar.warning(
                title="هشدار",
                content="لطفاً یک کالا را انتخاب کنید!",
                orient=Qt.Orientation.Horizontal,
                isClosable=True,
                position=InfoBarPosition.TOP,
                duration=2000,
                parent=self,
            )
            return

        if current_row < len(self.items):
            del self.items[current_row]
            self.items_table.removeRow(current_row)
            self.calculate_final()
    
    def calculate_final(self):
        if self._initializing or self._updating:
            return

        total = sum(item.total_price for item in self.items)
        try:
            discount = to_number(self.discount_input.text())
        except ValueError:
            discount = 0
        try:
            tax_rate = float(self.tax_rate_input.text().strip() or "0") / 100
        except ValueError:
            tax_rate = 0

        self._updating = True
        self.total_label.setText(format_price(total))
        tax_amount = int(total * tax_rate)
        self.tax_amount_label.setText(format_price(tax_amount))
        final_amount = max(0, total - discount + tax_amount)
        self.final_label.setText(format_price(final_amount))
        self._updating = False
        if hasattr(self, "paid_amount_input"):
            self.update_remaining_label()
    
    def save_invoice(self):
        if not self.customer:
            InfoBar.warning(
                title="خطا",
                content=f"لطفاً {self.person_label} را انتخاب کنید!",
                orient=Qt.Orientation.Horizontal,
                isClosable=True,
                position=InfoBarPosition.TOP,
                duration=2000,
                parent=self,
            )
            return


        # کنترل موجودی برای فروش (جلوگیری از موجودی منفی)
        if not self.is_purchase:
            for it in self.items:
                prod = ProductService.get_by_id(it.product_id)
                if prod and it.quantity > prod.stock:
                    InfoBar.error(
                        title="موجودی ناکافی",
                        content=f"«{prod.name}»: موجودی {prod.stock}، در فاکتور {it.quantity}",
                        orient=Qt.Orientation.Horizontal,
                        isClosable=True,
                        position=InfoBarPosition.TOP,
                        duration=4000,
                        parent=self,
                    )
                    return

        if not self.items:
            InfoBar.warning(
                title="خطا",
                content="لطفاً حداقل یک کالا به فاکتور اضافه کنید!",
                orient=Qt.Orientation.Horizontal,
                isClosable=True,
                position=InfoBarPosition.TOP,
                duration=2000,
                parent=self,
            )
            return

        try:
            discount = to_number(self.discount_input.text())
        except ValueError:
            discount = 0

        try:
            tax_rate = float(self.tax_rate_input.text().strip() or "0") / 100
        except ValueError:
            tax_rate = 0
        total = sum(item.total_price for item in self.items)
        tax_amount = int(total * tax_rate)

        from utils.jalali_date_combo import read_jalali_date

        date_value = read_jalali_date(self.year_combo, self.month_combo, self.day_combo)

        payment_type = self.payment_type_combo.currentData()
        account_id = self.account_combo.currentData()
        try:
            paid_amount = to_number(self.paid_amount_input.text())
        except ValueError:
            paid_amount = 0

        cheque_info = None
        if payment_type == "cheque":
            cheque_due_date = read_jalali_date(
                self.cheque_year_combo, self.cheque_month_combo, self.cheque_day_combo
            )
            cheque_info = {
                "amount": paid_amount,
                "due_date": cheque_due_date,
                "cheque_number": self.cheque_number_input.text().strip(),
                "bank_name": self.bank_name_input.text().strip(),
            }
            if not cheque_info["cheque_number"]:
                InfoBar.warning(
                    title="خطا",
                    content="لطفاً شماره چک را وارد کنید!",
                    orient=Qt.Orientation.Horizontal,
                    isClosable=True,
                    position=InfoBarPosition.TOP,
                    duration=2500,
                    parent=self,
                )
                return

        invoice_data = {
            'customer_id': self.customer.id,
            'customer_name': self.customer.name,
            'date': date_value,
            'description': self.desc_input.text().strip(),
            'items': self.items,
            'discount': discount,
        }

        username = AuthManager.get_current_user()

        try:
            if self.invoice:
                self.invoice_service.update_invoice(
                    self.invoice,
                    customer_id=invoice_data['customer_id'],
                    customer_name=invoice_data['customer_name'],
                    date=invoice_data['date'],
                    description=invoice_data['description'],
                    items=self.items,
                    discount=invoice_data['discount'],
                    tax_amount=tax_amount,
                    payment_type=payment_type,
                    account_id=account_id,
                    paid_amount=paid_amount,
                    cheque_info=cheque_info,
                    username=username,
                    finalize=True,
                )
            else:
                self.invoice_service.create_invoice(
                    customer_id=invoice_data['customer_id'],
                    customer_name=invoice_data['customer_name'],
                    date=invoice_data['date'],
                    description=invoice_data['description'],
                    items=self.items,
                    discount=invoice_data['discount'],
                    invoice_type=self.invoice_type,
                    tax_amount=tax_amount,
                    payment_type=payment_type,
                    account_id=account_id,
                    paid_amount=paid_amount,
                    cheque_info=cheque_info,
                    username=username,
                )

            self.accept()
        except Exception as exc:
            InfoBar.error(
                title="خطا",
                content=f"ذخیره فاکتور با خطا مواجه شد: {exc}",
                orient=Qt.Orientation.Horizontal,
                isClosable=True,
                position=InfoBarPosition.TOP,
                duration=3000,
                parent=self,
            )