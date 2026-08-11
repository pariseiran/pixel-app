#!/usr/bin/env python3
"""
موتور تست سناریو برای سامانه پیکسل

هدف: بدون کلیک دستی، صدها/هزاران سناریوی تصادفی و پارامتری را روی
لایهٔ سرویس و دیتابیس اجرا کند و نقض invariantها را گزارش دهد.

اجرا:
    cd "new pixel app"
    python tooling/scenario_stress_test.py
    python tooling/scenario_stress_test.py --rounds 2000
    python tooling/scenario_stress_test.py --seed 42

نکته: دیتابیس اصلی دست نمی‌خورد؛ همه چیز روی فایل موقت است.
"""

from __future__ import annotations

import argparse
import os
import random
import sys
import tempfile
import traceback
from dataclasses import dataclass, field
from typing import Any, Callable, List, Optional

# ---------------------------------------------------------------------------
# مسیر پروژه + دیتابیس موقت (قبل از import ماژول‌های برنامه)
# ---------------------------------------------------------------------------
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

_tmp_dir = tempfile.mkdtemp(prefix="pixel_stress_")
_tmp_db = os.path.join(_tmp_dir, "stress_test.db")

import database.connection as db_conn

db_conn.DB_PATH = _tmp_db

# Qt اختیاری — بعضی سیگنال‌ها ممکن است به اپ نیاز داشته باشند
try:
    from PyQt6.QtWidgets import QApplication

    _app = QApplication.instance() or QApplication([])
except Exception:
    _app = None

from database.connection import create_tables, db_session
from database.models import Person, Product, InvoiceItem
from services.person_service import PersonService
from services.product_service import ProductService
from services.invoice_service import InvoiceService
from services.invoice_calculator import InvoiceCalculator
from services.account_service import AccountService
from services.finance_service import FinanceService
from services.report_service import ReportService
from services.backup_service import BackupService
from services.cheque_service import ChequeService
from utils.constants import IMMEDIATE_PAYMENT_TYPES, PAYMENT_TYPES


# ---------------------------------------------------------------------------
# نتیجه و جمع‌آوری خطا
# ---------------------------------------------------------------------------
@dataclass
class Failure:
    scenario: str
    detail: str
    round_no: int = 0


@dataclass
class RunStats:
    rounds: int = 0
    scenarios_ok: int = 0
    scenarios_fail: int = 0
    failures: List[Failure] = field(default_factory=list)

    def ok(self, name: str):
        self.scenarios_ok += 1

    def fail(self, name: str, detail: str, round_no: int = 0):
        self.scenarios_fail += 1
        self.failures.append(Failure(name, detail, round_no))


# ---------------------------------------------------------------------------
# راه‌اندازی دیتابیس تمیز
# ---------------------------------------------------------------------------
def reset_database():
    create_tables()
    with db_session() as c:
        # ترتیب حذف با توجه به FK
        for table in (
            "cheque_history",
            "cheques",
            "account_transactions",
            "invoice_items",
            "invoices",
            "products",
            "categories",
            "persons",
            "accounts",
            "audit_log",
            "users",
            "settings",
        ):
            try:
                c.execute(f"DELETE FROM {table}")
            except Exception:
                pass


def seed_base_data(rng: random.Random):
    """چند شخص، کالا و حساب پایه برای سناریوها."""
    accounts = []
    for name, typ in (("صندوق", "cash"), ("بانک ملی", "bank"), ("بانک ملت", "bank")):
        try:
            acc_id = AccountService.create(name, typ, initial_balance=rng.randint(0, 5_000_000))
            accounts.append(acc_id)
        except Exception:
            # API ممکن است متفاوت باشد
            try:
                from database.models import Account  # noqa
            except Exception:
                pass

    # اگر AccountService.create شکل دیگری داشت
    if not accounts:
        with db_session() as c:
            for name, typ, bal in (
                ("صندوق", "cash", 1_000_000),
                ("بانک ملی", "bank", 2_000_000),
            ):
                c.execute(
                    "INSERT INTO accounts (name, type, balance) VALUES (?, ?, ?)",
                    (name, typ, bal),
                )
            c.execute("SELECT id FROM accounts")
            accounts = [r[0] for r in c.fetchall()]

    customers = []
    for i in range(8):
        p = Person(
            name=f"مشتری-{i+1}",
            phone=f"0912{1000000+i}",
            email=f"c{i}@test.local",
            address=f"آدرس {i+1}",
            type="customer",
        )
        p.save()
        customers.append(p)

    suppliers = []
    for i in range(4):
        p = Person(
            name=f"تامین-{i+1}",
            phone=f"0935{1000000+i}",
            email=f"s{i}@test.local",
            address=f"انبار {i+1}",
            type="supplier",
        )
        p.save()
        suppliers.append(p)

    products = []
    for i in range(15):
        prod = Product(
            name=f"کالا-{i+1}",
            buy_price=rng.randint(10_000, 200_000),
            sell_price=rng.randint(15_000, 350_000),
            stock=rng.randint(5, 80),
            min_stock=rng.randint(1, 5),
            category_id=None,
            description="",
        )
        # sell >= buy تا سناریو منطقی باشد
        if prod.sell_price < prod.buy_price:
            prod.sell_price = prod.buy_price + rng.randint(1000, 50_000)
        prod.save()
        products.append(prod)

    return {
        "accounts": accounts,
        "customers": customers,
        "suppliers": suppliers,
        "products": products,
    }


# ---------------------------------------------------------------------------
# Invariantها (قوانین که همیشه باید برقرار باشند)
# ---------------------------------------------------------------------------
def check_stock_non_negative(stats: RunStats, round_no: int):
    with db_session(commit=False) as c:
        c.execute("SELECT id, name, stock FROM products WHERE stock < 0")
        bad = c.fetchall()
    if bad:
        stats.fail(
            "stock_non_negative",
            f"موجودی منفی: {bad[:5]}",
            round_no,
        )
    else:
        stats.ok("stock_non_negative")


def check_invoice_totals(stats: RunStats, round_no: int):
    with db_session(commit=False) as c:
        c.execute(
            """
            SELECT i.id, i.code, i.total_amount, i.discount, i.tax_amount, i.final_amount,
                   COALESCE((SELECT SUM(total_price) FROM invoice_items WHERE invoice_id=i.id), 0)
            FROM invoices i
            """
        )
        rows = c.fetchall()
    for row in rows:
        inv_id, code, total, discount, tax, final, items_sum = row
        expected_final = max(0, (total or 0) - (discount or 0) + (tax or 0))
        if abs((total or 0) - (items_sum or 0)) > 1:
            stats.fail(
                "invoice_items_sum",
                f"فاکتور {code}: total={total} != sum(items)={items_sum}",
                round_no,
            )
            return
        if abs((final or 0) - expected_final) > 1:
            stats.fail(
                "invoice_final",
                f"فاکتور {code}: final={final} != expected={expected_final}",
                round_no,
            )
            return
    stats.ok("invoice_totals")


def check_orphan_items(stats: RunStats, round_no: int):
    with db_session(commit=False) as c:
        c.execute(
            """
            SELECT COUNT(*) FROM invoice_items ii
            LEFT JOIN invoices i ON i.id = ii.invoice_id
            WHERE i.id IS NULL
            """
        )
        n = c.fetchone()[0]
    if n:
        stats.fail("orphan_items", f"{n} قلم یتیم بدون فاکتور", round_no)
    else:
        stats.ok("orphan_items")


def check_paid_not_exceed_final(stats: RunStats, round_no: int):
    """پرداخت‌شده نباید خیلی بیشتر از مبلغ نهایی باشد (تلورانس کوچک)."""
    with db_session(commit=False) as c:
        c.execute(
            """
            SELECT code, final_amount, paid_amount FROM invoices
            WHERE paid_amount > final_amount + 1 AND status != 'canceled'
            """
        )
        bad = c.fetchall()
    if bad:
        stats.fail("paid_vs_final", f"پرداخت بیش از مبلغ: {bad[:3]}", round_no)
    else:
        stats.ok("paid_vs_final")


def run_all_invariants(stats: RunStats, round_no: int):
    check_stock_non_negative(stats, round_no)
    check_invoice_totals(stats, round_no)
    check_orphan_items(stats, round_no)
    check_paid_not_exceed_final(stats, round_no)


# ---------------------------------------------------------------------------
# سناریوهای قابل‌اجرا
# ---------------------------------------------------------------------------
def _make_items(rng: random.Random, products, max_lines=4, prefer_in_stock=True):
    picks = list(products)
    rng.shuffle(picks)
    items = []
    for prod in picks[: rng.randint(1, max_lines)]:
        stock = Product.get_by_id(prod.id)
        max_qty = max(1, (stock.stock if stock else 1))
        if prefer_in_stock:
            qty = rng.randint(1, min(5, max_qty))
        else:
            qty = rng.randint(1, 8)
        unit = stock.sell_price if stock else prod.sell_price
        items.append(
            InvoiceItem(
                product_id=prod.id,
                product_name=prod.name,
                quantity=qty,
                unit_price=unit,
                total_price=qty * unit,
            )
        )
    return items


def scenario_sale_happy(rng, data, stats, round_no):
    name = "sale_happy"
    try:
        customer = rng.choice(data["customers"])
        items = _make_items(rng, data["products"], prefer_in_stock=True)
        if not items:
            stats.ok(name)
            return
        # موجودی قبل
        before = {it.product_id: Product.get_by_id(it.product_id).stock for it in items}
        for it in items:
            if before[it.product_id] < it.quantity:
                # این سناریو فقط حالت خوشحال — رد شدن منطقی
                stats.ok(name + "_skip_low_stock")
                return

        total = InvoiceCalculator.calculate_total(items)
        discount = rng.choice([0, 0, 0, 1000, 5000])
        tax = rng.choice([0, 0, 1000])
        final = InvoiceCalculator.calculate_final(total, discount, tax)
        pay = rng.choice(["cash", "pos", "card_to_card", "paya", "credit"])
        acc = rng.choice(data["accounts"]) if data["accounts"] and pay != "credit" else None
        paid = 0 if pay == "credit" else final

        inv = InvoiceService.create_invoice(
            customer_id=customer.id,
            customer_name=customer.name,
            date="1404/05/01",
            description="stress sale",
            items=items,
            discount=discount,
            tax_amount=tax,
            payment_type=pay,
            account_id=acc,
            paid_amount=paid,
            invoice_type="sale",
            username="stress",
        )
        assert inv is not None and inv.id
        # موجودی باید کم شده باشد
        for it in items:
            after = Product.get_by_id(it.product_id).stock
            expected = before[it.product_id] - it.quantity
            if after != expected:
                stats.fail(
                    name,
                    f"موجودی کالا {it.product_id}: {after} != {expected}",
                    round_no,
                )
                return
        InvoiceService.finalize_invoice(inv.id, username="stress")
        stats.ok(name)
    except Exception as e:
        stats.fail(name, traceback.format_exc(limit=4), round_no)


def scenario_sale_over_stock(rng, data, stats, round_no):
    """تلاش برای فروش بیشتر از موجودی — یا باید خطا بدهد یا موجودی منفی نشود."""
    name = "sale_over_stock"
    try:
        products = [p for p in data["products"] if (Product.get_by_id(p.id) or p).stock >= 0]
        if not products:
            stats.ok(name + "_skip")
            return
        prod = Product.get_by_id(rng.choice(products).id)
        qty = prod.stock + rng.randint(1, 5)
        customer = rng.choice(data["customers"])
        item = InvoiceItem(
            product_id=prod.id,
            product_name=prod.name,
            quantity=qty,
            unit_price=prod.sell_price,
            total_price=qty * prod.sell_price,
        )
        before = prod.stock
        try:
            inv = InvoiceService.create_invoice(
                customer_id=customer.id,
                customer_name=customer.name,
                date="1404/05/02",
                description="over stock",
                items=[item],
                discount=0,
                tax_amount=0,
                payment_type="cash",
                account_id=data["accounts"][0] if data["accounts"] else None,
                paid_amount=item.total_price,
                invoice_type="sale",
                username="stress",
            )
            # اگر قبول کرد، موجودی نباید منفی باشد (یا برنامه باگ دارد)
            after = Product.get_by_id(prod.id).stock
            if after < 0:
                stats.fail(name, f"موجودی منفی شد: {before} - {qty} => {after}", round_no)
                return
            # اگر قبول کرد ولی موجودی منطقی ماند، فقط ثبت می‌کنیم
            stats.ok(name + "_accepted_without_negative")
        except Exception:
            # رد شدن تراکنش هم قابل قبول است
            after = Product.get_by_id(prod.id).stock
            if after != before:
                stats.fail(name, f"بعد از خطا موجودی عوض شد: {before} -> {after}", round_no)
                return
            stats.ok(name + "_rejected")
    except Exception as e:
        stats.fail(name, traceback.format_exc(limit=4), round_no)


def scenario_purchase(rng, data, stats, round_no):
    name = "purchase"
    try:
        supplier = rng.choice(data["suppliers"])
        picks = list(data["products"])
        rng.shuffle(picks)
        items = []
        before = {}
        for prod in picks[: rng.randint(1, 3)]:
            p = Product.get_by_id(prod.id)
            before[p.id] = p.stock
            qty = rng.randint(1, 10)
            unit = p.buy_price
            items.append(
                InvoiceItem(
                    product_id=p.id,
                    product_name=p.name,
                    quantity=qty,
                    unit_price=unit,
                    total_price=qty * unit,
                )
            )
        inv = InvoiceService.create_invoice(
            customer_id=supplier.id,
            customer_name=supplier.name,
            date="1404/05/03",
            description="stress purchase",
            items=items,
            discount=0,
            tax_amount=0,
            payment_type=rng.choice(["cash", "credit", "paya"]),
            account_id=data["accounts"][0] if data["accounts"] else None,
            paid_amount=0,
            invoice_type="purchase",
            username="stress",
        )
        for it in items:
            after = Product.get_by_id(it.product_id).stock
            expected = before[it.product_id] + it.quantity
            if after != expected:
                stats.fail(name, f"موجودی بعد خرید غلط: {after} != {expected}", round_no)
                return
        stats.ok(name)
    except Exception as e:
        stats.fail(name, traceback.format_exc(limit=4), round_no)


def scenario_sale_return(rng, data, stats, round_no):
    name = "sale_return"
    try:
        # یک فروش نهایی پیدا کن یا بساز
        sales = InvoiceService.get_all(invoice_type="sale")
        final_sales = [s for s in sales if getattr(s, "status", None) == "final"]
        if not final_sales:
            # بساز
            customer = rng.choice(data["customers"])
            items = _make_items(rng, data["products"], max_lines=2, prefer_in_stock=True)
            if not items:
                stats.ok(name + "_skip")
                return
            for it in items:
                p = Product.get_by_id(it.product_id)
                if p.stock < it.quantity:
                    stats.ok(name + "_skip_stock")
                    return
            inv = InvoiceService.create_invoice(
                customer_id=customer.id,
                customer_name=customer.name,
                date="1404/05/04",
                description="for return",
                items=items,
                payment_type="cash",
                account_id=data["accounts"][0] if data["accounts"] else None,
                paid_amount=InvoiceCalculator.calculate_total(items),
                invoice_type="sale",
                username="stress",
            )
            InvoiceService.finalize_invoice(inv.id, username="stress")
            target_id = inv.id
        else:
            target_id = rng.choice(final_sales).id

        before_items = InvoiceService.load_items(target_id)
        before_stock = {
            it.product_id: Product.get_by_id(it.product_id).stock for it in before_items
        }
        ok, result = InvoiceService.create_sale_return(target_id, username="stress")
        if not ok:
            # اگر قبلاً برگشت خورده یا محدودیت دارد — فقط fail نکن مگر crash
            stats.ok(name + "_rejected:" + str(result)[:80])
            return
        for it in before_items:
            after = Product.get_by_id(it.product_id).stock
            expected = before_stock[it.product_id] + it.quantity
            if after != expected:
                stats.fail(
                    name,
                    f"بعد برگشت موجودی غلط کالا {it.product_id}: {after} != {expected}",
                    round_no,
                )
                return
        stats.ok(name)
    except Exception as e:
        stats.fail(name, traceback.format_exc(limit=4), round_no)


def scenario_delete_draft(rng, data, stats, round_no):
    name = "delete_draft"
    try:
        customer = rng.choice(data["customers"])
        items = _make_items(rng, data["products"], max_lines=1, prefer_in_stock=True)
        if not items:
            stats.ok(name + "_skip")
            return
        p = Product.get_by_id(items[0].product_id)
        if p.stock < items[0].quantity:
            stats.ok(name + "_skip_stock")
            return
        before = p.stock
        inv = InvoiceService.create_invoice(
            customer_id=customer.id,
            customer_name=customer.name,
            date="1404/05/05",
            description="draft delete",
            items=items,
            payment_type="credit",
            paid_amount=0,
            invoice_type="sale",
            username="stress",
            finalize=False,
        )
        mid = Product.get_by_id(items[0].product_id).stock
        ok, msg = InvoiceService.delete(inv.id, username="stress")
        after = Product.get_by_id(items[0].product_id).stock
        if not ok:
            stats.fail(name, f"حذف پیش‌نویس شکست: {msg}", round_no)
            return
        # بعد از حذف، موجودی باید به قبل برگردد (اگر create موجودی را کم کرده)
        if after != before:
            # برخی طراحی‌ها فقط هنگام final کم می‌کنند
            if after == mid:
                stats.fail(name, f"حذف موجودی را برنگرداند: before={before} mid={mid} after={after}", round_no)
                return
        stats.ok(name)
    except Exception as e:
        stats.fail(name, traceback.format_exc(limit=4), round_no)


def scenario_calculator(rng, data, stats, round_no):
    name = "calculator"
    try:
        for _ in range(20):
            q = rng.randint(-3, 50)
            price = rng.randint(-100, 1_000_000)
            total = InvoiceCalculator.calculate_item_total(q, price)
            if total < 0:
                stats.fail(name, f"total منفی: q={q} p={price} t={total}", round_no)
                return
            disc = rng.randint(-1000, 50000)
            tax = rng.randint(-1000, 50000)
            final = InvoiceCalculator.calculate_final(total, disc, tax)
            if final < 0:
                stats.fail(name, f"final منفی: {final}", round_no)
                return
        stats.ok(name)
    except Exception as e:
        stats.fail(name, str(e), round_no)


def scenario_reports_no_crash(rng, data, stats, round_no):
    name = "reports"
    try:
        ReportService.daily_sales("1404/05/01")
        ReportService.debtors(limit=20)
        ReportService.low_stock_products()
        ReportService.top_selling_products(limit=5)
        FinanceService.get_total_sales()
        FinanceService.get_receivables()
        FinanceService.get_payables()
        stats.ok(name)
    except Exception as e:
        stats.fail(name, traceback.format_exc(limit=4), round_no)


def scenario_search(rng, data, stats, round_no):
    name = "search"
    try:
        kw = rng.choice(["کالا", "مشتری", "1", "xyz_not_found", ""])
        ProductService.search(kw) if hasattr(ProductService, "search") else ProductService.get_all()
        PersonService.search(kw) if hasattr(PersonService, "search") else None
        InvoiceService.search(kw, invoice_type="sale")
        stats.ok(name)
    except Exception as e:
        stats.fail(name, traceback.format_exc(limit=4), round_no)


def scenario_product_crud(rng, data, stats, round_no):
    name = "product_crud"
    try:
        p = Product(
            name=f"موقت-{rng.randint(1, 99999)}",
            buy_price=rng.randint(1000, 9000),
            sell_price=rng.randint(10000, 20000),
            stock=rng.randint(0, 20),
            min_stock=1,
        )
        p.save()
        loaded = Product.get_by_id(p.id)
        if not loaded or loaded.name != p.name:
            stats.fail(name, "load بعد از save شکست", round_no)
            return
        ok, msg = ProductService.delete(p.id)
        if not ok:
            stats.fail(name, f"حذف کالای آزاد شکست: {msg}", round_no)
            return
        if Product.get_by_id(p.id) is not None:
            stats.fail(name, "بعد از حذف هنوز در DB است", round_no)
            return
        stats.ok(name)
    except Exception as e:
        stats.fail(name, traceback.format_exc(limit=4), round_no)


def scenario_cheque_lifecycle(rng, data, stats, round_no):
    """ایجاد چک دریافتی/صادره + تغییر وضعیت وصول/برگشت/لغو."""
    name = "cheque_lifecycle"
    try:
        person = rng.choice(data["customers"] + data["suppliers"])
        direction = "received" if person in data["customers"] else "issued"
        amount = rng.randint(50_000, 2_000_000)
        due = f"1404/{rng.randint(6,12):02d}/{rng.randint(1,28):02d}"
        cid = ChequeService.create(
            direction=direction,
            person_id=person.id,
            person_name=person.name,
            amount=amount,
            due_date=due,
            cheque_number=f"CHQ-{rng.randint(1000,9999)}",
            bank_name=rng.choice(["ملی", "ملت", "صادرات", ""]),
            account_id=data["accounts"][0] if data["accounts"] else None,
            description="stress cheque",
        )
        if not cid:
            stats.fail(name, "create چک None برگرداند", round_no)
            return
        ch = ChequeService.get_by_id(cid)
        if not ch or ch["status"] != "pending":
            stats.fail(name, f"وضعیت اولیه غلط: {ch}", round_no)
            return
        new_status = rng.choice(["passed", "bounced", "canceled"])
        ChequeService.update_status(cid, new_status)
        ch2 = ChequeService.get_by_id(cid)
        if not ch2 or ch2["status"] != new_status:
            stats.fail(name, f"بعد از update_status: {ch2}", round_no)
            return
        ChequeService.get_all()
        ChequeService.get_upcoming(days=60)
        if rng.random() < 0.3:
            ChequeService.delete(cid)
        stats.ok(name)
    except Exception as e:
        stats.fail(name, traceback.format_exc(limit=5), round_no)


def scenario_sale_with_cheque(rng, data, stats, round_no):
    """فاکتور فروش با تسویه چکی."""
    name = "sale_with_cheque"
    try:
        customer = rng.choice(data["customers"])
        items = _make_items(rng, data["products"], max_lines=2, prefer_in_stock=True)
        if not items:
            stats.ok(name + "_skip")
            return
        for it in items:
            p = Product.get_by_id(it.product_id)
            if p.stock < it.quantity:
                stats.ok(name + "_skip_stock")
                return
        total = InvoiceCalculator.calculate_total(items)
        cheque_info = {
            "amount": total,
            "due_date": "1404/08/15",
            "cheque_number": f"S{rng.randint(10000,99999)}",
            "bank_name": "ملی",
        }
        inv = InvoiceService.create_invoice(
            customer_id=customer.id,
            customer_name=customer.name,
            date="1404/05/10",
            description="sale cheque",
            items=items,
            payment_type="cheque",
            account_id=data["accounts"][0] if data["accounts"] else None,
            paid_amount=total,
            cheque_info=cheque_info,
            invoice_type="sale",
            username="stress",
        )
        InvoiceService.finalize_invoice(inv.id, username="stress")
        cheques = [c for c in ChequeService.get_all() if c.get("invoice_id") == inv.id]
        if not cheques:
            stats.fail(name, "چک مرتبط با فاکتور ساخته نشد", round_no)
            return
        stats.ok(name)
    except Exception as e:
        stats.fail(name, traceback.format_exc(limit=5), round_no)


def scenario_multi_invoices_burst(rng, data, stats, round_no):
    """چند فاکتور فروش پشت‌سرهم در یک دور."""
    name = "multi_invoices"
    try:
        n = rng.randint(3, 8)
        created = 0
        for _ in range(n):
            customer = rng.choice(data["customers"])
            items = _make_items(rng, data["products"], max_lines=2, prefer_in_stock=True)
            if not items:
                continue
            ok_stock = True
            for it in items:
                p = Product.get_by_id(it.product_id)
                if not p or p.stock < it.quantity:
                    ok_stock = False
                    break
            if not ok_stock:
                continue
            total = InvoiceCalculator.calculate_total(items)
            pay = rng.choice(["cash", "pos", "credit", "paya"])
            inv = InvoiceService.create_invoice(
                customer_id=customer.id,
                customer_name=customer.name,
                date="1404/05/11",
                description=f"burst-{created}",
                items=items,
                payment_type=pay,
                account_id=data["accounts"][0] if data["accounts"] and pay != "credit" else None,
                paid_amount=0 if pay == "credit" else total,
                invoice_type="sale",
                username="stress",
            )
            if rng.random() < 0.7:
                InvoiceService.finalize_invoice(inv.id, username="stress")
            created += 1
        stats.ok(name + f"_n{created}")
    except Exception as e:
        stats.fail(name, traceback.format_exc(limit=5), round_no)


def scenario_edit_draft(rng, data, stats, round_no):
    """ویرایش فاکتور پیش‌نویس: تغییر اقلام و بررسی موجودی."""
    name = "edit_draft"
    try:
        customer = rng.choice(data["customers"])
        items = _make_items(rng, data["products"], max_lines=1, prefer_in_stock=True)
        if not items:
            stats.ok(name + "_skip")
            return
        p0 = Product.get_by_id(items[0].product_id)
        if p0.stock < items[0].quantity:
            stats.ok(name + "_skip_stock")
            return
        before0 = p0.stock
        inv = InvoiceService.create_invoice(
            customer_id=customer.id,
            customer_name=customer.name,
            date="1404/05/12",
            description="edit me",
            items=items,
            payment_type="credit",
            paid_amount=0,
            invoice_type="sale",
            username="stress",
            finalize=False,
        )
        if inv.status != "draft":
            # بعضی نسخه‌ها ممکن است final کنند — فقط ویرایش draft مجاز است
            stats.ok(name + "_not_draft")
            return
        mid0 = Product.get_by_id(items[0].product_id).stock
        # اقلام جدید
        new_items = _make_items(rng, data["products"], max_lines=2, prefer_in_stock=True)
        if not new_items:
            stats.ok(name + "_skip_new")
            return
        for it in new_items:
            pp = Product.get_by_id(it.product_id)
            # موجودی فعلی بعد از کم‌شدن فاکتور اول
            need = it.quantity
            if pp.id == items[0].product_id:
                # موجودی فعلی mid0 است؛ برای اقلام جدید باید کافی باشد
                pass
            if pp.stock < need and pp.id != items[0].product_id:
                stats.ok(name + "_skip_new_stock")
                return
        before_map = {p.id: Product.get_by_id(p.id).stock for p in data["products"]}
        InvoiceService.update_invoice(
            inv,
            customer_id=customer.id,
            customer_name=customer.name,
            date="1404/05/13",
            description="edited",
            items=new_items,
            discount=0,
            tax_amount=0,
            payment_type="credit",
            paid_amount=0,
            username="stress",
        )
        # موجودی هیچ‌کدام نباید منفی باشد
        for p in data["products"]:
            st = Product.get_by_id(p.id)
            if st and st.stock < 0:
                stats.fail(name, f"موجودی منفی بعد ویرایش: {st.name}={st.stock}", round_no)
                return
        # اقلام فاکتور باید با new_items هم‌خوان باشد
        loaded = InvoiceService.load_items(inv.id)
        if len(loaded) != len(new_items):
            stats.fail(name, f"تعداد اقلام بعد ویرایش {len(loaded)} != {len(new_items)}", round_no)
            return
        stats.ok(name)
    except Exception as e:
        stats.fail(name, traceback.format_exc(limit=5), round_no)


def scenario_edit_final_blocked(rng, data, stats, round_no):
    """ویرایش فاکتور نهایی باید رد شود."""
    name = "edit_final_blocked"
    try:
        customer = rng.choice(data["customers"])
        items = _make_items(rng, data["products"], max_lines=1, prefer_in_stock=True)
        if not items:
            stats.ok(name + "_skip")
            return
        p = Product.get_by_id(items[0].product_id)
        if p.stock < items[0].quantity:
            stats.ok(name + "_skip_stock")
            return
        inv = InvoiceService.create_invoice(
            customer_id=customer.id,
            customer_name=customer.name,
            date="1404/05/14",
            description="final block",
            items=items,
            payment_type="credit",
            paid_amount=0,
            invoice_type="sale",
            username="stress",
        )
        InvoiceService.finalize_invoice(inv.id, username="stress")
        inv2 = InvoiceService.get_by_id(inv.id)
        try:
            InvoiceService.update_invoice(
                inv2,
                customer_id=customer.id,
                customer_name=customer.name,
                date="1404/05/14",
                description="should fail",
                items=items,
                username="stress",
            )
            stats.fail(name, "ویرایش فاکتور نهایی باید خطا می‌داد", round_no)
        except ValueError:
            stats.ok(name)
        except Exception as e:
            # هر خطای کنترل‌شده قابل قبول است
            stats.ok(name + "_err:" + type(e).__name__)
    except Exception as e:
        stats.fail(name, traceback.format_exc(limit=5), round_no)


def scenario_partial_payment(rng, data, stats, round_no):
    """پرداخت جزئی — مانده باید final - paid باشد."""
    name = "partial_payment"
    try:
        customer = rng.choice(data["customers"])
        items = _make_items(rng, data["products"], max_lines=2, prefer_in_stock=True)
        if not items:
            stats.ok(name + "_skip")
            return
        for it in items:
            if Product.get_by_id(it.product_id).stock < it.quantity:
                stats.ok(name + "_skip_stock")
                return
        total = InvoiceCalculator.calculate_total(items)
        if total < 2:
            stats.ok(name + "_skip_small")
            return
        paid = total // 2
        inv = InvoiceService.create_invoice(
            customer_id=customer.id,
            customer_name=customer.name,
            date="1404/05/15",
            description="partial",
            items=items,
            payment_type="cash",
            account_id=data["accounts"][0] if data["accounts"] else None,
            paid_amount=paid,
            invoice_type="sale",
            username="stress",
        )
        InvoiceService.finalize_invoice(inv.id, username="stress")
        inv2 = InvoiceService.get_by_id(inv.id)
        remaining = (inv2.final_amount or 0) - (inv2.paid_amount or 0)
        if remaining < 0:
            stats.fail(name, f"مانده منفی: final={inv2.final_amount} paid={inv2.paid_amount}", round_no)
            return
        if abs(remaining - (total - paid)) > 1:
            stats.fail(name, f"مانده غلط: {remaining} vs {total - paid}", round_no)
            return
        stats.ok(name)
    except Exception as e:
        stats.fail(name, traceback.format_exc(limit=5), round_no)


def scenario_person_crud(rng, data, stats, round_no):
    name = "person_crud"
    try:
        p = Person(
            name=f"شخص-موقت-{rng.randint(1,99999)}",
            phone=f"0900{rng.randint(1000000,9999999)}",
            email="t@test.local",
            address="تست",
            type=rng.choice(["customer", "supplier", "both"]),
        )
        p.save()
        loaded = Person.get_by_id(p.id) if hasattr(Person, "get_by_id") else None
        if loaded is None:
            # fallback via service
            loaded = PersonService.get_by_id(p.id)
        if not loaded:
            stats.fail(name, "شخص بعد از save پیدا نشد", round_no)
            return
        PersonService.search(p.name[:4])
        ok, msg = PersonService.delete(p.id)
        # اگر جایی استفاده شده باشد ممکن است fail شود — فقط crash نباید
        if ok and PersonService.get_by_id(p.id) is not None:
            stats.fail(name, "بعد از حذف هنوز هست", round_no)
            return
        stats.ok(name)
    except Exception as e:
        stats.fail(name, traceback.format_exc(limit=5), round_no)


def scenario_account_ledger(rng, data, stats, round_no):
    name = "account_ledger"
    try:
        if not data["accounts"]:
            stats.ok(name + "_skip")
            return
        acc_id = rng.choice(data["accounts"])
        before = AccountService.get_by_id(acc_id)
        delta = rng.randint(1000, 50_000)
        AccountService.record_transaction(
            acc_id, delta, "manual", "stress adjust", invoice_id=None
        )
        after = AccountService.get_by_id(acc_id)
        if after["balance"] != before["balance"] + delta:
            stats.fail(
                name,
                f"موجودی حساب: {before['balance']} + {delta} != {after['balance']}",
                round_no,
            )
            return
        AccountService.get_ledger(acc_id, limit=50)
        stats.ok(name)
    except Exception as e:
        stats.fail(name, traceback.format_exc(limit=5), round_no)


def scenario_backup(rng, data, stats, round_no):
    name = "backup"
    try:
        ok, path = BackupService.create_backup()
        if not ok:
            stats.fail(name, f"بکاپ شکست: {path}", round_no)
            return
        files = BackupService.list_backups()
        if not files:
            stats.fail(name, "list_backups خالی بعد از create", round_no)
            return
        stats.ok(name)
    except Exception as e:
        stats.fail(name, traceback.format_exc(limit=5), round_no)


def scenario_empty_items_rejected(rng, data, stats, round_no):
    """فاکتور بدون قلم نباید داده خراب بسازد."""
    name = "empty_items"
    try:
        customer = rng.choice(data["customers"])
        try:
            inv = InvoiceService.create_invoice(
                customer_id=customer.id,
                customer_name=customer.name,
                date="1404/05/16",
                description="empty",
                items=[],
                payment_type="credit",
                paid_amount=0,
                invoice_type="sale",
                username="stress",
            )
            # اگر قبول کرد، حداقل final باید 0 باشد
            if inv and (inv.final_amount or 0) != 0:
                stats.fail(name, f"فاکتور خالی با مبلغ {inv.final_amount}", round_no)
                return
            stats.ok(name + "_accepted_zero")
        except Exception:
            stats.ok(name + "_rejected")
    except Exception as e:
        stats.fail(name, traceback.format_exc(limit=4), round_no)


def scenario_double_finalize(rng, data, stats, round_no):
    """دوبار نهایی‌سازی نباید کرش کند یا وضعیت را خراب کند."""
    name = "double_finalize"
    try:
        customer = rng.choice(data["customers"])
        items = _make_items(rng, data["products"], max_lines=1, prefer_in_stock=True)
        if not items:
            stats.ok(name + "_skip")
            return
        if Product.get_by_id(items[0].product_id).stock < items[0].quantity:
            stats.ok(name + "_skip_stock")
            return
        inv = InvoiceService.create_invoice(
            customer_id=customer.id,
            customer_name=customer.name,
            date="1404/05/17",
            description="dbl final",
            items=items,
            payment_type="credit",
            paid_amount=0,
            invoice_type="sale",
            username="stress",
            finalize=False,
        )
        ok1, _ = InvoiceService.finalize_invoice(inv.id, username="stress")
        ok2, _ = InvoiceService.finalize_invoice(inv.id, username="stress")
        inv2 = InvoiceService.get_by_id(inv.id)
        if inv2.status != "final":
            stats.fail(name, f"وضعیت بعد از finalize: {inv2.status}", round_no)
            return
        # بار دوم باید False یا بی‌اثر باشد، نه exception
        stats.ok(name)
    except Exception as e:
        stats.fail(name, traceback.format_exc(limit=5), round_no)


def scenario_purchase_then_sale_chain(rng, data, stats, round_no):
    """خرید بعد فروش همان کالا — موجودی باید سازگار بماند."""
    name = "purchase_sale_chain"
    try:
        prod = Product.get_by_id(rng.choice(data["products"]).id)
        supplier = rng.choice(data["suppliers"])
        customer = rng.choice(data["customers"])
        before = prod.stock
        buy_qty = rng.randint(2, 10)
        item_buy = InvoiceItem(
            product_id=prod.id,
            product_name=prod.name,
            quantity=buy_qty,
            unit_price=prod.buy_price,
            total_price=buy_qty * prod.buy_price,
        )
        InvoiceService.create_invoice(
            customer_id=supplier.id,
            customer_name=supplier.name,
            date="1404/05/18",
            description="chain buy",
            items=[item_buy],
            payment_type="credit",
            paid_amount=0,
            invoice_type="purchase",
            username="stress",
        )
        mid = Product.get_by_id(prod.id).stock
        if mid != before + buy_qty:
            stats.fail(name, f"بعد خرید: {mid} != {before}+{buy_qty}", round_no)
            return
        sell_qty = rng.randint(1, buy_qty)
        item_sell = InvoiceItem(
            product_id=prod.id,
            product_name=prod.name,
            quantity=sell_qty,
            unit_price=prod.sell_price,
            total_price=sell_qty * prod.sell_price,
        )
        InvoiceService.create_invoice(
            customer_id=customer.id,
            customer_name=customer.name,
            date="1404/05/18",
            description="chain sell",
            items=[item_sell],
            payment_type="credit",
            paid_amount=0,
            invoice_type="sale",
            username="stress",
        )
        after = Product.get_by_id(prod.id).stock
        if after != mid - sell_qty:
            stats.fail(name, f"بعد فروش: {after} != {mid}-{sell_qty}", round_no)
            return
        stats.ok(name)
    except Exception as e:
        stats.fail(name, traceback.format_exc(limit=5), round_no)


def scenario_delete_product_in_use(rng, data, stats, round_no):
    """حذف کالای استفاده‌شده در فاکتور باید مسدود شود."""
    name = "delete_product_in_use"
    try:
        sales = InvoiceService.get_all(invoice_type="sale")
        product_id = None
        for inv in sales:
            items = InvoiceService.load_items(inv.id)
            if items:
                product_id = items[0].product_id
                break
        if not product_id:
            stats.ok(name + "_skip")
            return
        ok, msg = ProductService.delete(product_id)
        if ok:
            stats.fail(name, "حذف کالای داخل فاکتور نباید موفق شود", round_no)
            return
        if Product.get_by_id(product_id) is None:
            stats.fail(name, "کالا بعد از رد حذف، از DB رفته", round_no)
            return
        stats.ok(name)
    except Exception as e:
        stats.fail(name, traceback.format_exc(limit=5), round_no)


SCENARIOS: List[Callable] = [
    scenario_calculator,
    scenario_sale_happy,
    scenario_sale_over_stock,
    scenario_purchase,
    scenario_sale_return,
    scenario_delete_draft,
    scenario_reports_no_crash,
    scenario_search,
    scenario_product_crud,
    # جدید
    scenario_cheque_lifecycle,
    scenario_sale_with_cheque,
    scenario_multi_invoices_burst,
    scenario_edit_draft,
    scenario_edit_final_blocked,
    scenario_partial_payment,
    scenario_person_crud,
    scenario_account_ledger,
    scenario_backup,
    scenario_empty_items_rejected,
    scenario_double_finalize,
    scenario_purchase_then_sale_chain,
    scenario_delete_product_in_use,
]


# ---------------------------------------------------------------------------
# runner
# ---------------------------------------------------------------------------
def main():
    parser = argparse.ArgumentParser(description="Pixel scenario stress test")
    parser.add_argument("--rounds", type=int, default=500, help="تعداد دور سناریو (پیش‌فرض ۵۰۰)")
    parser.add_argument("--seed", type=int, default=None, help="seed تصادفی برای تکرارپذیری")
    parser.add_argument(
        "--stop-on-fail",
        action="store_true",
        help="با اولین خطا متوقف شو",
    )
    args = parser.parse_args()

    seed = args.seed if args.seed is not None else random.randint(1, 1_000_000)
    rng = random.Random(seed)

    print("=" * 60)
    print("Pixel Scenario Stress Test")
    print(f"DB موقت: {_tmp_db}")
    print(f"seed: {seed}")
    print(f"rounds: {args.rounds}")
    print("=" * 60)

    # کم کردن نویز لاگ (خطاهای عمدی مثل موجودی ناکافی)
    import logging
    logging.disable(logging.CRITICAL)

    reset_database()
    data = seed_base_data(rng)
    stats = RunStats()

    for i in range(1, args.rounds + 1):
        stats.rounds = i
        scenario = rng.choice(SCENARIOS)
        scenario(rng, data, stats, i)
        # هر ۲۰ دور invariantها
        if i % 20 == 0 or i == args.rounds:
            run_all_invariants(stats, i)
            # refresh product list (ممکن است حذف/اضافه شده باشد)
            data["products"] = ProductService.get_all() if hasattr(ProductService, "get_all") else [
                Product.get_by_id(r[0])
                for r in []
            ]
            # fallback reload products
            with db_session(commit=False) as c:
                c.execute("SELECT id FROM products")
                ids = [r[0] for r in c.fetchall()]
            data["products"] = [Product.get_by_id(i) for i in ids if Product.get_by_id(i)]

            if args.stop_on_fail and stats.scenarios_fail:
                break

        if i % 100 == 0:
            print(
                f"  ... round {i}/{args.rounds} | ok={stats.scenarios_ok} fail={stats.scenarios_fail}"
            )

    print()
    print("=" * 60)
    print(f"تمام شد. rounds={stats.rounds}")
    print(f"سناریوهای OK:   {stats.scenarios_ok}")
    print(f"سناریوهای FAIL: {stats.scenarios_fail}")
    print("=" * 60)

    # گروه‌بندی خطاها
    if stats.failures:
        print("\n--- خلاصه خطاها ---")
        by_name = {}
        for f in stats.failures:
            by_name.setdefault(f.scenario, []).append(f)
        for name, items in sorted(by_name.items(), key=lambda x: -len(x[1])):
            print(f"\n[{name}] × {len(items)}")
            # فقط ۲ نمونه از هر نوع
            for sample in items[:2]:
                detail = sample.detail.strip().splitlines()[0][:200]
                print(f"  round {sample.round_no}: {detail}")
        print("\nنتیجه: FAIL — باگ یا رفتار غیرمنتظره پیدا شد.")
        return 1

    print("\nنتیجه: PASS — در این تعداد سناریو نقض invariant دیده نشد.")
    return 0


if __name__ == "__main__":
    try:
        code = main()
    finally:
        # پاکسازی فایل موقت
        try:
            if os.path.exists(_tmp_db):
                os.remove(_tmp_db)
            for suffix in ("-wal", "-shm"):
                p = _tmp_db + suffix
                if os.path.exists(p):
                    os.remove(p)
            os.rmdir(_tmp_dir)
        except Exception:
            pass
    sys.exit(code)
