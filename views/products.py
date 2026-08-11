from PyQt6.QtWidgets import QTableWidgetItem
from PyQt6.QtCore import Qt
from widgets.crud_page import CrudPage
from database.models import Product
from services.product_service import ProductService
from utils.table_helpers import create_text_item, create_number_item, create_center_item
from utils.helpers import format_price
from views.products_dialog import ProductDialog
from utils.events import events


class ProductsWidget(CrudPage):
    """ویجت مدیریت کالاها با استفاده از CrudPage"""

    #: حذف کالا فقط برای مدیر سیستم مجاز است
    admin_only_delete = True

    def __init__(self, parent=None):
        super().__init__(parent)  # اول super صدا زده شود
        self.setObjectName("productsWidget")  # سپس objectName تنظیم شود
        # رفرش خودکار بعد از هر تغییر در کالاها یا دسته‌بندی‌ها (از هر جای برنامه)
        events.product_changed.connect(self.load_data)
        events.category_changed.connect(self.load_data)
    
    def get_service(self):
        return ProductService()
    
    def get_headers(self):
        return ["کد", "نام کالا", "قیمت خرید", "قیمت فروش", "موجودی", "حداقل موجودی", "وضعیت"]
    
    def get_column_widths(self):
        return [48, 145, 108, 108, 72, 72, 95]
    
    def get_title(self):
        return "مدیریت کالاها"
    
    def create_item(self, product, row):
        self.table.setItem(row, 0, create_center_item(product.id))
        self.table.setItem(row, 1, create_text_item(product.name))
        self.table.setItem(row, 2, create_number_item(format_price(product.buy_price)))
        self.table.setItem(row, 3, create_number_item(format_price(product.sell_price)))
        
        stock_item = create_number_item(str(product.stock))
        if product.min_stock > 0 and product.stock < product.min_stock:
            stock_item.setBackground(Qt.GlobalColor.red)
            stock_item.setForeground(Qt.GlobalColor.white)
        self.table.setItem(row, 4, stock_item)
        
        self.table.setItem(row, 5, create_number_item(str(product.min_stock)))
        
        status_text = "✔️ کافی" if product.stock >= product.min_stock else "⚠️ کم موجودی"
        status_item = create_center_item(status_text)
        if product.stock < product.min_stock:
            status_item.setBackground(Qt.GlobalColor.red)
            status_item.setForeground(Qt.GlobalColor.white)
        self.table.setItem(row, 6, status_item)
    
    def get_add_dialog(self):
        return ProductDialog(self)
    
    def get_edit_dialog(self, product_id):
        product = Product.get_by_id(product_id)
        if product:
            return ProductDialog(self, product)
        return None
    
    def get_search_placeholder(self):
        return "جستجوی کالا..."