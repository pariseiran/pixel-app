import os
import sys
import unittest

from PyQt6.QtWidgets import QApplication, QTableWidgetItem

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from database.connection import create_tables, get_connection
from database.models import Category, Product, Invoice, InvoiceItem, Person
from services.product_service import ProductService
from views.sales_dialogs import SelectCustomerDialog


class ProductServiceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        create_tables()
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("DELETE FROM invoice_items")
        cursor.execute("DELETE FROM invoices")
        cursor.execute("DELETE FROM products")
        cursor.execute("DELETE FROM categories")
        cursor.execute("DELETE FROM persons")
        conn.commit()
        conn.close()

    def test_delete_blocked_when_product_is_used_in_invoice(self):
        category = Category(name="الکترونیک")
        category.save()

        product = Product(name="لپ‌تاپ", buy_price=1000, sell_price=1500, stock=5, min_stock=1, category_id=category.id)
        product.save()

        invoice = Invoice(customer_name="مشتری تست", date="1403/01/01")
        invoice.save()

        item = InvoiceItem(invoice_id=invoice.id, product_id=product.id, product_name=product.name, quantity=1, unit_price=product.sell_price, total_price=product.sell_price)
        item.save()

        result = ProductService.delete(product.id)

        self.assertIsInstance(result, tuple)
        self.assertFalse(result[0])
        self.assertIn("استفاده", result[1])

        reloaded = Product.get_by_id(product.id)
        self.assertIsNotNone(reloaded)

    def test_select_customer_accepts_double_click_signal_argument(self):
        person = Person(name="مشتری تست", phone="09120000000", email="a@b.com", address="تهران", type="customer")
        person.save()

        dialog = SelectCustomerDialog()
        dialog.customers = [person]
        dialog.table.setRowCount(1)
        dialog.table.setItem(0, 0, QTableWidgetItem(str(person.id)))
        dialog.table.setItem(0, 1, QTableWidgetItem(person.name))
        dialog.table.setItem(0, 2, QTableWidgetItem(person.phone or ""))
        dialog.table.selectRow(0)

        dialog.select_customer(dialog.table.item(0, 0))

        self.assertIsNotNone(dialog.selected_customer)
        self.assertEqual(dialog.selected_customer.id, person.id)


if __name__ == "__main__":
    unittest.main()
