from PyQt6.QtWidgets import QLabel, QComboBox, QHBoxLayout
from PyQt6.QtCore import Qt
from widgets.base_dialog import BaseDialog
from database.models import Product, Category
from database.models.category import DuplicateCategoryError
from utils.helpers import format_price
from qfluentwidgets import InfoBar, InfoBarPosition, LineEdit, PushButton, FluentIcon, MessageBox
from utils.events import events


class CategoryDialog(BaseDialog):
    def __init__(self, parent=None):
        super().__init__("افزودن دسته‌بندی جدید", "نام دسته‌بندی را وارد کنید", parent)
        self.setup_ui()
    
    def setup_ui(self):
        form = self.create_form()
        self.name_input = self.create_input("نام دسته‌بندی")
        form.addRow("نام:", self.name_input)
        self.main_layout.addLayout(form)
        self.add_buttons(self.save)
    
    def save(self):
        name = self.name_input.text().strip()
        if not name:
            InfoBar.warning(
                title="خطا",
                content="لطفاً نام دسته‌بندی را وارد کنید!",
                orient=Qt.Orientation.Horizontal,
                isClosable=True,
                position=InfoBarPosition.TOP,
                duration=2000,
                parent=self
            )
            return
        category = Category()
        category.name = name
        try:
            category.save()
        except DuplicateCategoryError as e:
            InfoBar.warning(
                title="خطا",
                content=str(e),
                orient=Qt.Orientation.Horizontal,
                isClosable=True,
                position=InfoBarPosition.TOP,
                duration=3000,
                parent=self
            )
            return
        except Exception as e:
            InfoBar.error(
                title="خطا",
                content=f"ثبت دسته‌بندی ناموفق بود: {str(e)}",
                orient=Qt.Orientation.Horizontal,
                isClosable=True,
                position=InfoBarPosition.TOP,
                duration=3000,
                parent=self
            )
            return
        events.category_changed.emit()
        self.accept()


class ProductDialog(BaseDialog):
    def __init__(self, parent=None, product=None):
        self.product = product
        self._updating = False
        self._initializing = True  # ← فلگ جلوگیری از اجرای Signalها هنگام ساخت
        
        if product:
            title = "ویرایش کالا"
            self.next_id = product.id
        else:
            title = "افزودن کالا جدید"
            self.next_id = Product.get_next_id()
        
        super().__init__(title, "اطلاعات کالا را وارد کنید", parent)
        
        # ====== مرحله ۱: ساخت UI ======
        self.setup_ui()
        
        # ====== مرحله ۲: پر کردن داده‌ها ======
        self.load_data()
        
        # ====== مرحله ۳: اتصال Signalها ======
        self.connect_signals()
        
        # ====== مرحله ۴: آماده ======
        self._initializing = False
    
    def setup_ui(self):
        """فقط ساخت ویجت‌ها - بدون Signal و بدون داده"""
        form = self.create_form()
        
        # کد کالا
        self.code_input = self.create_input("کد کالا")
        self.code_input.setText(str(self.next_id))
        form.addRow("کد کالا:", self.code_input)
        
        # نام کالا
        self.name_input = self.create_input("نام کالا")
        form.addRow("نام کالا:", self.name_input)
        
        # قیمت خرید
        self.buy_price_input = LineEdit()
        self.buy_price_input.setPlaceholderText("قیمت خرید *")
        self.buy_price_input.setAlignment(Qt.AlignmentFlag.AlignRight)
        form.addRow("قیمت خرید:", self.buy_price_input)
        
        # قیمت فروش
        self.sell_price_input = LineEdit()
        self.sell_price_input.setPlaceholderText("قیمت فروش")
        self.sell_price_input.setAlignment(Qt.AlignmentFlag.AlignRight)
        form.addRow("قیمت فروش:", self.sell_price_input)
        
        # موجودی
        self.stock_input = self.create_input("موجودی")
        form.addRow("موجودی:", self.stock_input)
        
        # حداقل موجودی
        self.min_stock_input = self.create_input("حداقل موجودی")
        form.addRow("حداقل موجودی:", self.min_stock_input)
        
        # ====== دسته‌بندی ======
        category_layout = QHBoxLayout()
        
        self.category_combo = QComboBox()
        self.category_combo.setMinimumWidth(200)
        category_layout.addWidget(self.category_combo)
        
        btn_add_category = PushButton("+")
        btn_add_category.setFixedSize(30, 30)
        btn_add_category.setToolTip("افزودن دسته‌بندی جدید")
        btn_add_category.clicked.connect(self.add_new_category)
        category_layout.addWidget(btn_add_category)
        
        btn_delete_category = PushButton("-")
        btn_delete_category.setFixedSize(30, 30)
        btn_delete_category.setToolTip("حذف دسته‌بندی انتخاب شده")
        btn_delete_category.clicked.connect(self.delete_selected_category)
        category_layout.addWidget(btn_delete_category)
        
        form.addRow("دسته‌بندی:", category_layout)
        
        # توضیحات
        self.desc_input = self.create_input("توضیحات")
        form.addRow("توضیحات:", self.desc_input)
        
        self.main_layout.addLayout(form)
        self.add_buttons(self.save)
    
    def load_data(self):
        """پر کردن داده‌ها. بارگذاری دسته‌بندی‌ها باید همیشه انجام شود (چه
        افزودن، چه ویرایش) - قبلاً این‌کار فقط در حالت ویرایش انجام می‌شد
        و برای کالای جدید، فهرست دسته‌بندی‌ها همیشه خالی می‌ماند."""
        self.load_categories()

        if not self.product:
            return
        
        # نام
        self.name_input.setText(self.product.name)
        
        # قیمت خرید
        if self.product.buy_price:
            self.buy_price_input.setText(format_price(self.product.buy_price))
        
        # قیمت فروش
        if self.product.sell_price:
            self.sell_price_input.setText(format_price(self.product.sell_price))
        
        # موجودی
        if self.product.stock:
            self.stock_input.setText(str(self.product.stock))
        
        # حداقل موجودی
        if self.product.min_stock:
            self.min_stock_input.setText(str(self.product.min_stock))
        
        # دسته‌بندی
        if self.product.category_id:
            for i in range(self.category_combo.count()):
                if self.category_combo.itemData(i) == self.product.category_id:
                    self.category_combo.setCurrentIndex(i)
                    break
        
        # توضیحات
        if self.product.description:
            self.desc_input.setText(self.product.description)
    
    def connect_signals(self):
        """اتصال Signalها بعد از پر شدن داده‌ها"""
        self.buy_price_input.textChanged.connect(self.on_buy_price_changed)
        self.sell_price_input.textChanged.connect(self.on_sell_price_changed)
    
    def load_categories(self):
        self.category_combo.clear()
        self.category_combo.addItem("بدون دسته‌بندی", None)
        categories = Category.get_all()
        for cat in categories:
            self.category_combo.addItem(cat.name, cat.id)
    
    def add_new_category(self):
        dialog = CategoryDialog(self)
        if dialog.exec():
            self.load_categories()
            new_categories = Category.get_all()
            if new_categories:
                latest = new_categories[-1]
                for i in range(self.category_combo.count()):
                    if self.category_combo.itemData(i) == latest.id:
                        self.category_combo.setCurrentIndex(i)
                        break
            InfoBar.success(
                title="موفق",
                content="دسته‌بندی جدید اضافه شد!",
                orient=Qt.Orientation.Horizontal,
                isClosable=True,
                position=InfoBarPosition.TOP,
                duration=2000,
                parent=self
            )
    
    def delete_selected_category(self):
        category_id = self.category_combo.currentData()
        category_name = self.category_combo.currentText()
        if category_id is None:
            InfoBar.warning(
                title="هشدار",
                content="لطفاً یک دسته‌بندی معتبر را انتخاب کنید!",
                orient=Qt.Orientation.Horizontal,
                isClosable=True,
                position=InfoBarPosition.TOP,
                duration=2000,
                parent=self
            )
            return
        products = Product.get_all()
        has_product = False
        for p in products:
            if p.category_id == category_id:
                has_product = True
                break
        if has_product:
            InfoBar.warning(
                title="خطا",
                content=f"دسته‌بندی '{category_name}' دارای کالا است و نمی‌توان آن را حذف کرد!",
                orient=Qt.Orientation.Horizontal,
                isClosable=True,
                position=InfoBarPosition.TOP,
                duration=3000,
                parent=self
            )
            return
        msg = MessageBox(
            "تأیید حذف",
            f"آیا از حذف دسته‌بندی '{category_name}' مطمئن هستید؟",
            self
        )
        if msg.exec():
            category = Category.get_by_id(category_id)
            if category:
                category.delete()
                self.load_categories()
                InfoBar.success(
                    title="موفق",
                    content=f"دسته‌بندی '{category_name}' با موفقیت حذف شد!",
                    orient=Qt.Orientation.Horizontal,
                    isClosable=True,
                    position=InfoBarPosition.TOP,
                    duration=2000,
                    parent=self
                )
    
    def on_buy_price_changed(self):
        """زمانی که قیمت خرید تغییر می‌کند"""
        if self._initializing or self._updating:
            return
        
        self._updating = True
        
        raw_text = self.buy_price_input.text().strip()
        number_text = ''.join(filter(str.isdigit, raw_text))
        
        if number_text:
            number = int(number_text)
            self.buy_price_input.setText(format_price(number))
            sell_price = int(number * 1.25)
            self.sell_price_input.setText(format_price(sell_price))
        else:
            self.buy_price_input.setText("")
            self.sell_price_input.setText("")
        
        self._updating = False
    
    def on_sell_price_changed(self):
        """زمانی که قیمت فروش تغییر می‌کند"""
        if self._initializing or self._updating:
            return
        
        self._updating = True
        
        raw_text = self.sell_price_input.text().strip()
        number_text = ''.join(filter(str.isdigit, raw_text))
        
        if number_text:
            number = int(number_text)
            self.sell_price_input.setText(format_price(number))
        else:
            self.sell_price_input.setText("")
        
        self._updating = False
    
    def save(self):
        code_text = self.code_input.text().strip()
        if not code_text:
            InfoBar.warning(
                title="خطا",
                content="لطفاً کد کالا را وارد کنید!",
                orient=Qt.Orientation.Horizontal,
                isClosable=True,
                position=InfoBarPosition.TOP,
                duration=2000,
                parent=self
            )
            return
        
        try:
            product_id = int(code_text)
        except ValueError:
            InfoBar.warning(
                title="خطا",
                content="کد کالا باید عدد باشد!",
                orient=Qt.Orientation.Horizontal,
                isClosable=True,
                position=InfoBarPosition.TOP,
                duration=2000,
                parent=self
            )
            return
        
        if not self.product or self.product.id != product_id:
            existing = Product.get_by_id(product_id)
            if existing:
                InfoBar.warning(
                    title="خطا",
                    content=f"کد {product_id} قبلاً برای کالای '{existing.name}' استفاده شده است!",
                    orient=Qt.Orientation.Horizontal,
                    isClosable=True,
                    position=InfoBarPosition.TOP,
                    duration=3000,
                    parent=self
                )
                return
        
        name = self.name_input.text().strip()
        
        buy_raw = self.buy_price_input.text().strip()
        buy_number_text = ''.join(filter(str.isdigit, buy_raw))
        
        if not buy_number_text:
            InfoBar.warning(
                title="خطا",
                content="لطفاً قیمت خرید را وارد کنید!",
                orient=Qt.Orientation.Horizontal,
                isClosable=True,
                position=InfoBarPosition.TOP,
                duration=2000,
                parent=self
            )
            return
        
        buy_price = int(buy_number_text)
        
        sell_raw = self.sell_price_input.text().strip()
        sell_number_text = ''.join(filter(str.isdigit, sell_raw))
        sell_price = int(sell_number_text) if sell_number_text else int(buy_price * 1.25)
        
        if sell_price < buy_price:
            InfoBar.warning(
                title="خطا",
                content="قیمت فروش نمی‌تواند از قیمت خرید کمتر باشد!",
                orient=Qt.Orientation.Horizontal,
                isClosable=True,
                position=InfoBarPosition.TOP,
                duration=3000,
                parent=self
            )
            return
        
        stock_text = self.stock_input.text().strip()
        min_stock_text = self.min_stock_input.text().strip()
        description = self.desc_input.text().strip()
        
        if not name:
            InfoBar.warning(
                title="خطا",
                content="لطفاً نام کالا را وارد کنید!",
                orient=Qt.Orientation.Horizontal,
                isClosable=True,
                position=InfoBarPosition.TOP,
                duration=2000,
                parent=self
            )
            return
        
        try:
            stock = int(stock_text) if stock_text else 0
        except ValueError:
            stock = 0
        
        try:
            min_stock = int(min_stock_text) if min_stock_text else 0
        except ValueError:
            min_stock = 0
        
        category_id = self.category_combo.currentData()
        
        if self.product:
            product = self.product
            product.id = product_id
        else:
            product = Product()
            product.id = product_id
        
        product.name = name
        product.buy_price = buy_price
        product.sell_price = sell_price
        product.stock = stock
        product.min_stock = min_stock
        product.category_id = category_id
        product.description = description
        try:
            product.save()
        except Exception as e:
            InfoBar.error(
                title="خطا",
                content=f"ثبت کالا ناموفق بود: {str(e)}",
                orient=Qt.Orientation.Horizontal,
                isClosable=True,
                position=InfoBarPosition.TOP,
                duration=3000,
                parent=self
            )
            return

        events.product_changed.emit()
        self.accept()