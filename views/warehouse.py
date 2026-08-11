# views/warehouse.py
from PyQt6.QtWidgets import QTableWidgetItem
from PyQt6.QtCore import Qt
from widgets.crud_page import CrudPage
from database.models import Product
from services.product_service import ProductService
from utils.table_helpers import create_text_item, create_number_item, create_center_item
from utils.events import events


class WarehouseWidget(CrudPage):
    """ویجت مدیریت انبار"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("warehouseWidget")
        # رفرش خودکار: موجودی انبار با ثبت کالای جدید و همچنین با هر
        # فاکتور فروش/خرید (که موجودی را کم/زیاد می‌کند) تغییر می‌کند
        events.product_changed.connect(self.load_data)
        events.invoice_changed.connect(self.load_data)
    
    def get_service(self):
        return ProductService()
    
    def get_headers(self):
        return ["شناسه", "نام کالا", "موجودی", "قیمت خرید", "قیمت فروش", "حداقل موجودی"]
    
    def get_column_widths(self):
        return [48, 145, 72, 108, 108, 85]
    
    def get_title(self):
        return "مدیریت انبار"
    
    def create_item(self, product, row):
        self.table.setItem(row, 0, create_center_item(product.id))
        self.table.setItem(row, 1, create_text_item(product.name))
        self.table.setItem(row, 2, create_number_item(product.stock))
        self.table.setItem(row, 3, create_number_item(product.buy_price))
        self.table.setItem(row, 4, create_number_item(product.sell_price))
        self.table.setItem(row, 5, create_number_item(product.min_stock))
    
    def get_add_dialog(self):
        from views.products_dialog import ProductDialog
        return ProductDialog(self)
    
    def get_edit_dialog(self, product_id):
        product = Product.get_by_id(product_id)
        if product:
            from views.products_dialog import ProductDialog
            return ProductDialog(self, product)
        return None
    
    def get_search_placeholder(self):
        return "جستجوی کالاها..."