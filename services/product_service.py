import logging

from database.connection import db_session
from database.models import Product, Category, InvoiceItem
from utils.events import events

logger = logging.getLogger(__name__)


class ProductService:
    @staticmethod
    def get_all():
        try:
            return Product.get_all()
        except Exception:
            logger.exception("Error in ProductService.get_all")
            return []

    @staticmethod
    def get_all_products():
        return ProductService.get_all()

    @staticmethod
    def get_by_id(product_id):
        try:
            return Product.get_by_id(product_id)
        except Exception:
            logger.exception("Error in ProductService.get_by_id")
            return None

    @staticmethod
    def search(keyword):
        """جستجو با SQL (نام یا شناسه) — نه فیلتر در حافظه."""
        try:
            keyword = (keyword or "").strip()
            if not keyword:
                return ProductService.get_all()
            return Product.search(keyword)
        except Exception:
            logger.exception("Error in ProductService.search")
            return []

    @staticmethod
    def delete(product_id):
        try:
            product = Product.get_by_id(product_id)
            if not product:
                return False, "کالا پیدا نشد"

            with db_session(commit=False) as c:
                c.execute(
                    "SELECT COUNT(*) FROM invoice_items WHERE product_id=?",
                    (product_id,),
                )
                used = c.fetchone()[0]

            if used:
                return False, "این کالا در فاکتور استفاده شده است و قابل حذف نیست!"

            product.delete()
            events.product_changed.emit()
            return True, "حذف با موفقیت انجام شد"
        except Exception as e:
            logger.exception("Error in ProductService.delete")
            return False, f"خطا در حذف: {str(e)}"

    @staticmethod
    def get_categories():
        try:
            return Category.get_all()
        except Exception:
            logger.exception("Error in ProductService.get_categories")
            return []

    @staticmethod
    def reduce_stock(product_id, quantity, cursor=None):
        """کم‌کردن موجودی. اگر cursor داده شود از همان تراکنش مشترک استفاده می‌کند."""
        try:
            product = Product.get_by_id(product_id, cursor=cursor)
            if product:
                if product.stock < quantity:
                    raise ValueError(
                        f"موجودی کالا '{product.name}' کافی نیست! (موجودی: {product.stock})"
                    )
                product.stock -= quantity
                product.save(cursor=cursor)
                return True
            return False
        except ValueError:
            raise
        except Exception as e:
            logger.exception("Error in ProductService.reduce_stock")
            raise e

    @staticmethod
    def increase_stock(product_id, quantity, cursor=None):
        """افزایش موجودی کالا - برای فاکتور خرید استفاده می‌شود."""
        try:
            product = Product.get_by_id(product_id, cursor=cursor)
            if product:
                product.stock += quantity
                product.save(cursor=cursor)
                return True
            return False
        except Exception as e:
            logger.exception("Error in ProductService.increase_stock")
            raise e

    @staticmethod
    def adjust_stock(product_id, quantity_delta, cursor=None):
        """تغییر موجودی با یک دلتا (مثبت یا منفی)."""
        if quantity_delta == 0:
            return True
        if quantity_delta > 0:
            return ProductService.increase_stock(product_id, quantity_delta, cursor=cursor)
        return ProductService.reduce_stock(product_id, -quantity_delta, cursor=cursor)

    @staticmethod
    def get_low_stock():
        """کالاهایی که موجودی آن‌ها به حداقل مجاز رسیده یا کمتر شده است."""
        try:
            with db_session(commit=False) as c:
                c.execute(
                    """
                    SELECT p.*, c.name as category_name
                    FROM products p
                    LEFT JOIN categories c ON p.category_id = c.id
                    WHERE p.stock <= p.min_stock
                    ORDER BY p.id
                    """
                )
                rows = c.fetchall()
            return [Product._row_to_product(Product, row) for row in rows]
        except Exception:
            logger.exception("Error in ProductService.get_low_stock")
            return []
