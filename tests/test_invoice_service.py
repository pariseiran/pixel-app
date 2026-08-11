#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""تست‌های واحد لایهٔ سرویس فاکتور / موجودی / پرداخت / برگشت."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

_tmp = tempfile.mkdtemp(prefix="pixel_unit_")
_db = os.path.join(_tmp, "unit_test.db")

import database.connection as db_conn

db_conn.DB_PATH = _db

try:
    from PyQt6.QtWidgets import QApplication

    _app = QApplication.instance() or QApplication([])
except Exception:
    _app = None

from database.connection import create_tables
from database.models import Product, Person, InvoiceItem
from services.invoice_service import InvoiceService
from services.invoice_calculator import InvoiceCalculator
from services.product_service import ProductService
from services.account_service import AccountService
from services.finance_service import FinanceService


def _person(name="مشتری تست", ptype="customer"):
    p = Person(name=name, phone="0", type=ptype)
    p.save()
    return p


def _product(name="کالا", buy=100, sell=200, stock=50):
    p = Product(name=name, buy_price=buy, sell_price=sell, stock=stock, min_stock=1)
    p.save()
    return p


def _item(product, qty, price=None):
    price = price if price is not None else product.sell_price
    return InvoiceItem(
        product_id=product.id,
        product_name=product.name,
        quantity=qty,
        unit_price=price,
        total_price=qty * price,
        cost_price=product.buy_price,
    )


class InvoiceCalculatorTests(unittest.TestCase):
    def test_total_and_final(self):
        items = [
            InvoiceItem(quantity=2, unit_price=1000, total_price=2000),
            InvoiceItem(quantity=1, unit_price=500, total_price=500),
        ]
        total = InvoiceCalculator.calculate_total(items)
        self.assertEqual(total, 2500)
        final = InvoiceCalculator.calculate_final(total, discount=100, tax_amount=50)
        self.assertEqual(final, 2450)


class InvoiceServiceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        create_tables()
        cls.account_id = AccountService.create("صندوق تست", type="cash", initial_balance=0)

    def test_create_final_atomic(self):
        person = _person("A")
        product = _product("P1", stock=10, sell=1000)
        inv = InvoiceService.create_invoice(
            customer_id=person.id,
            customer_name=person.name,
            date="1404/01/01",
            description="t",
            items=[_item(product, 3, 1000)],
            payment_type="credit",
            paid_amount=0,
            finalize=True,
        )
        self.assertEqual(inv.status, "final")
        self.assertEqual(Product.get_by_id(product.id).stock, 7)
        bal = FinanceService.get_person_balance(person.id)
        self.assertEqual(bal, 3000)

    def test_oversell_raises_and_no_partial(self):
        person = _person("B")
        product = _product("P2", stock=2, sell=500)
        with self.assertRaises(Exception):
            InvoiceService.create_invoice(
                customer_id=person.id,
                customer_name=person.name,
                date="1404/01/01",
                description="t",
                items=[_item(product, 5, 500)],
                payment_type="credit",
                paid_amount=0,
                finalize=True,
            )
        self.assertEqual(Product.get_by_id(product.id).stock, 2)

    def test_paid_greater_than_final_rejected(self):
        person = _person("C")
        product = _product("P3", stock=10, sell=1000)
        with self.assertRaises(ValueError):
            InvoiceService.create_invoice(
                customer_id=person.id,
                customer_name=person.name,
                date="1404/01/01",
                description="t",
                items=[_item(product, 1, 1000)],
                payment_type="cash",
                account_id=self.account_id,
                paid_amount=1500,
                finalize=True,
            )
        self.assertEqual(Product.get_by_id(product.id).stock, 10)

    def test_cash_without_account_rejected(self):
        person = _person("D")
        product = _product("P4", stock=10, sell=1000)
        with self.assertRaises(ValueError):
            InvoiceService.create_invoice(
                customer_id=person.id,
                customer_name=person.name,
                date="1404/01/01",
                description="t",
                items=[_item(product, 1, 1000)],
                payment_type="cash",
                account_id=None,
                paid_amount=1000,
                finalize=True,
            )

    def test_sale_return_reduces_debt(self):
        person = _person("E")
        product = _product("P5", stock=20, sell=1000)
        inv = InvoiceService.create_invoice(
            customer_id=person.id,
            customer_name=person.name,
            date="1404/01/01",
            description="sale",
            items=[_item(product, 10, 1000)],
            payment_type="credit",
            paid_amount=0,
            finalize=True,
        )
        self.assertEqual(FinanceService.get_person_balance(person.id), 10_000)
        ok, ret = InvoiceService.create_sale_return(inv.id, username="test")
        self.assertTrue(ok, msg=str(ret))
        self.assertEqual(FinanceService.get_person_balance(person.id), 0)
        self.assertEqual(Product.get_by_id(product.id).stock, 20)

    def test_cancel_restores_stock(self):
        person = _person("F")
        product = _product("P6", stock=15, sell=200)
        inv = InvoiceService.create_invoice(
            customer_id=person.id,
            customer_name=person.name,
            date="1404/01/01",
            description="c",
            items=[_item(product, 4, 200)],
            payment_type="credit",
            paid_amount=0,
            finalize=True,
        )
        self.assertEqual(Product.get_by_id(product.id).stock, 11)
        ok, msg = InvoiceService.cancel_invoice(inv.id, username="admin", reason="test")
        self.assertTrue(ok, msg=msg)
        self.assertEqual(Product.get_by_id(product.id).stock, 15)
        self.assertEqual(FinanceService.get_person_balance(person.id), 0)

    def test_cash_sale_updates_account(self):
        person = _person("G")
        product = _product("P7", stock=10, sell=1000)
        before = AccountService.get_by_id(self.account_id)["balance"]
        InvoiceService.create_invoice(
            customer_id=person.id,
            customer_name=person.name,
            date="1404/01/01",
            description="cash",
            items=[_item(product, 2, 1000)],
            payment_type="cash",
            account_id=self.account_id,
            paid_amount=2000,
            finalize=True,
        )
        after = AccountService.get_by_id(self.account_id)["balance"]
        self.assertEqual(after - before, 2000)
        self.assertEqual(FinanceService.get_person_balance(person.id), 0)



    def test_invoice_code_uses_invoice_year(self):
        person = _person("Y")
        product = _product("PY", stock=5, sell=100)
        inv = InvoiceService.create_invoice(
            customer_id=person.id,
            customer_name=person.name,
            date="1403/11/01",
            description="old year",
            items=[_item(product, 1, 100)],
            payment_type="credit",
            paid_amount=0,
            finalize=True,
        )
        self.assertTrue(inv.code.startswith("INV-1403-"), msg=inv.code)

    def test_codes_unique_sequence(self):
        person = _person("Z")
        product = _product("PZ", stock=20, sell=50)
        codes = set()
        for _ in range(5):
            inv = InvoiceService.create_invoice(
                customer_id=person.id,
                customer_name=person.name,
                date="1404/06/01",
                description="seq",
                items=[_item(product, 1, 50)],
                payment_type="credit",
                paid_amount=0,
                finalize=True,
            )
            codes.add(inv.code)
        self.assertEqual(len(codes), 5)


class BackupTests(unittest.TestCase):
    def test_backup_creates_file(self):
        from services.backup_service import BackupService

        create_tables()
        ok, path = BackupService.create_backup()
        self.assertTrue(ok, msg=str(path))
        self.assertTrue(os.path.exists(path))


if __name__ == "__main__":
    unittest.main(verbosity=2)
