#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
تولید دادهٔ دمو با نتایج ثابت (Golden Data)

اجرا از ریشهٔ پروژه:
  python tooling/generate_demo_data.py

به‌صورت پیش‌فرض دیتابیس پاک و از صفر پر می‌شود (--keep-data برای حفظ دادهٔ قبلی).
در پایان، لیست دقیق «چه چیزی باید در برنامه ببینی» چاپ می‌شود.
"""

from __future__ import annotations

import argparse
import os
import sys

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

import jdatetime

from database.connection import create_tables, db_session
from database.models import Product, Person, InvoiceItem
from services.account_service import AccountService
from services.invoice_service import InvoiceService
from services.person_service import PersonService
from services.product_service import ProductService
from services.report_service import ReportService
from services.finance_service import FinanceService
from services.invoice_calculator import InvoiceCalculator

TAG = "[دمو]"
TODAY = jdatetime.date.today().strftime("%Y/%m/%d")


def _ensure_cash_account():
    accounts = AccountService.get_all()
    if accounts:
        return accounts[0]["id"]
    return AccountService.create("صندوق [دمو]", type="cash", initial_balance=0)


def _make_product(name, buy, sell, stock, min_stock=5):
    p = Product(
        name=f"{name} {TAG}",
        buy_price=buy,
        sell_price=sell,
        stock=stock,
        min_stock=min_stock,
        description="داده دمو",
    )
    p.save()
    return p


def _make_person(name, ptype="customer"):
    person = Person(
        name=f"{name} {TAG}",
        phone="09000000000",
        email="",
        address="دمو",
        type=ptype,
    )
    person.save()
    return person


def _item(product, qty, unit_price=None):
    price = unit_price if unit_price is not None else product.sell_price
    return InvoiceItem(
        product_id=product.id,
        product_name=product.name,
        quantity=qty,
        unit_price=price,
        total_price=qty * price,
        cost_price=product.buy_price,
    )


def _create_and_finalize(
    *,
    person,
    items,
    invoice_type,
    payment_type,
    paid_amount,
    account_id,
    desc,
):
    inv = InvoiceService.create_invoice(
        customer_id=person.id,
        customer_name=person.name,
        date=TODAY,
        description=desc,
        items=items,
        discount=0,
        tax_amount=0,
        payment_type=payment_type,
        account_id=account_id,
        paid_amount=paid_amount,
        invoice_type=invoice_type,
        username="demo",
    )
    InvoiceService.finalize_invoice(inv.id, username="demo")
    inv = InvoiceService.get_by_id(inv.id)
    return inv


def generate():
    create_tables()
    account_id = _ensure_cash_account()

    # ---- اشخاص ثابت ----
    akbari = _make_person("آقای اکبری", "customer")       # بدهکار ۲ میلیون
    asghari = _make_person("آقای اصغری", "customer")     # بدهکار ۸ میلیون
    rezaei = _make_person("تامین‌کننده رضایی", "supplier")  # بستانکار ما ۳ میلیون

    # ---- کالاها (موجودی اولیه مشخص) ----
    # بعد از فروش/خرید موجودی نهایی را خودمان حساب می‌کنیم
    berenj = _make_product("برنج ۱۰ کیلویی", buy=800_000, sell=1_000_000, stock=50)
    roghan = _make_product("روغن ۱.۸", buy=150_000, sell=200_000, stock=100)
    chay = _make_product("چای ۵۰۰ گرم", buy=80_000, sell=120_000, stock=80)
    qand = _make_product("قند ۲ کیلویی", buy=90_000, sell=130_000, stock=60)

    # ---- فاکتور فروش اکبری: ۲ × برنج = ۲٬۰۰۰٬۰۰۰ نسیه ----
    inv_akbari = _create_and_finalize(
        person=akbari,
        items=[_item(berenj, 2, 1_000_000)],
        invoice_type="sale",
        payment_type="credit",
        paid_amount=0,
        account_id=None,
        desc=f"فروش نسیه دمو به اکبری {TAG}",
    )
    # موجودی برنج: 50-2=48

    # ---- فاکتور فروش اصغری: ۸ میلیون نسیه ----
    # 6×برنج (6M) + 10×روغن (2M) = 8M
    inv_asghari = _create_and_finalize(
        person=asghari,
        items=[
            _item(berenj, 6, 1_000_000),
            _item(roghan, 10, 200_000),
        ],
        invoice_type="sale",
        payment_type="credit",
        paid_amount=0,
        account_id=None,
        desc=f"فروش نسیه دمو به اصغری {TAG}",
    )
    # برنج: 48-6=42 | روغن: 100-10=90

    # ---- خرید از رضایی: ۳ میلیون نسیه (بدهی ما به تامین‌کننده) ----
    # 20 × چای با قیمت خرید 150_000 = 3_000_000
    inv_rezaei = _create_and_finalize(
        person=rezaei,
        items=[_item(chay, 20, 150_000)],
        invoice_type="purchase",
        payment_type="credit",
        paid_amount=0,
        account_id=None,
        desc=f"خرید نسیه دمو از رضایی {TAG}",
    )
    # چای: 80+20=100

    # ---- یک فروش نقدی کامل (نباید بدهی بسازد) ----
    cash_customer = _make_person("مشتری نقدی", "customer")
    inv_cash = _create_and_finalize(
        person=cash_customer,
        items=[_item(qand, 2, 130_000)],
        invoice_type="sale",
        payment_type="cash",
        paid_amount=260_000,
        account_id=account_id,
        desc=f"فروش نقدی دمو {TAG}",
    )
    # قند: 60-2=58

    # ---- محاسبهٔ واقعی از سرویس‌ها برای راستی‌آزمایی ----
    bal_akbari = FinanceService.get_person_balance(akbari.id, as_supplier=False)
    bal_asghari = FinanceService.get_person_balance(asghari.id, as_supplier=False)
    bal_rezaei = FinanceService.get_person_balance(rezaei.id, as_supplier=True)
    debtors = ReportService.debtors(limit=50)
    receivables = FinanceService.get_receivables()
    payables = FinanceService.get_payables()

    stock = {
        "berenj": Product.get_by_id(berenj.id).stock,
        "roghan": Product.get_by_id(roghan.id).stock,
        "chay": Product.get_by_id(chay.id).stock,
        "qand": Product.get_by_id(qand.id).stock,
    }

    expected = {
        "akbari_debt": 2_000_000,
        "asghari_debt": 8_000_000,
        "rezaei_payable": 3_000_000,
        "stock_berenj": 42,
        "stock_roghan": 90,
        "stock_chay": 100,
        "stock_qand": 58,
        "cash_sale_amount": 260_000,
    }

    ok = True
    checks = []

    def check(label, actual, want):
        nonlocal ok
        passed = actual == want
        if not passed:
            ok = False
        checks.append((label, actual, want, passed))

    check("طلب اکبری", bal_akbari, expected["akbari_debt"])
    check("طلب اصغری", bal_asghari, expected["asghari_debt"])
    check("بدهی به رضایی", bal_rezaei, expected["rezaei_payable"])
    check("موجودی برنج", stock["berenj"], expected["stock_berenj"])
    check("موجودی روغن", stock["roghan"], expected["stock_roghan"])
    check("موجودی چای", stock["chay"], expected["stock_chay"])
    check("موجودی قند", stock["qand"], expected["stock_qand"])

    return {
        "ok": ok,
        "checks": checks,
        "expected": expected,
        "names": {
            "akbari": akbari.name,
            "asghari": asghari.name,
            "rezaei": rezaei.name,
            "cash": cash_customer.name,
            "berenj": berenj.name,
            "roghan": roghan.name,
            "chay": chay.name,
            "qand": qand.name,
        },
        "invoices": {
            "akbari": inv_akbari.code,
            "asghari": inv_asghari.code,
            "rezaei": inv_rezaei.code,
            "cash": inv_cash.code,
        },
        "debtors": debtors,
        "receivables": receivables,
        "payables": payables,
    }


def print_report(result):
    e = result["expected"]
    n = result["names"]
    inv = result["invoices"]

    lines = []
    lines.append("=" * 60)
    lines.append("  دادهٔ دمو ساخته شد — چک‌لیست دستی داخل برنامه")
    lines.append("=" * 60)
    lines.append("")
    lines.append("۱) گزارشات → بدهکاران / مطالبات")
    lines.append(f"   • {n['akbari']}  → باید طلب = {e['akbari_debt']:,} تومان")
    lines.append(f"   • {n['asghari']} → باید طلب = {e['asghari_debt']:,} تومان")
    lines.append(f"   • {n['cash']}     → نباید در بدهکاران باشد (نقد تسویه شده)")
    lines.append("")
    lines.append("۲) خرید / بدهی به تامین‌کننده")
    lines.append(f"   • {n['rezaei']} → بدهی ما = {e['rezaei_payable']:,} تومان")
    lines.append("")
    lines.append("۳) انبار / کالا")
    lines.append(f"   • {n['berenj']} → موجودی {e['stock_berenj']}")
    lines.append(f"   • {n['roghan']}  → موجودی {e['stock_roghan']}")
    lines.append(f"   • {n['chay']}    → موجودی {e['stock_chay']}")
    lines.append(f"   • {n['qand']}    → موجودی {e['stock_qand']}")
    lines.append("")
    lines.append("۴) فاکتورهای ساخته‌شده (کد)")
    lines.append(f"   • فروش اکبری:  {inv['akbari']}")
    lines.append(f"   • فروش اصغری: {inv['asghari']}")
    lines.append(f"   • خرید رضایی:  {inv['rezaei']}")
    lines.append(f"   • فروش نقدی:   {inv['cash']}  (مبلغ {e['cash_sale_amount']:,})")
    lines.append("")
    lines.append("۵) راستی‌آزمایی خودکار سرویس‌ها")
    for label, actual, want, passed in result["checks"]:
        mark = "OK" if passed else "FAIL"
        lines.append(f"   [{mark}] {label}: واقعی={actual:,} | انتظار={want:,}")
    lines.append("")
    if result["ok"]:
        lines.append("نتیجه سرویس‌ها: PASS — اگر در UI فرق دیدی، مشکل از نمایش/گزارش است.")
    else:
        lines.append("نتیجه سرویس‌ها: FAIL — منطق ثبت/موجودی مشکل دارد.")
    lines.append("=" * 60)
    text = "\n".join(lines)
    print(text)

    out = os.path.join(PROJECT_ROOT, "tooling", "DEMO_EXPECTED.md")
    with open(out, "w", encoding="utf-8") as f:
        f.write("# نتایج مورد انتظار دمو\n\n")
        f.write("```\n")
        f.write(text)
        f.write("\n```\n")
    print(f"\nفایل ذخیره شد: {out}")


def reset_database():
    """پاک کردن فایل دیتابیس و ساخت مجدد جدول‌ها (دادهٔ قبلی حذف می‌شود)."""
    from database.connection import DB_PATH, create_tables
    if os.path.exists(DB_PATH):
        # فایل‌های جانبی sqlite را هم پاک کن
        for suffix in ("", "-wal", "-shm"):
            path = DB_PATH + suffix if suffix else DB_PATH
            if os.path.exists(path):
                os.remove(path)
                print(f"حذف شد: {path}")
    create_tables()
    print("جداول از نو ساخته شدند.")


def main():
    parser = argparse.ArgumentParser(description="Generate golden demo data for Pixel")
    parser.add_argument(
        "--yes",
        action="store_true",
        help="بدون سؤال تأیید اجرا شود",
    )
    parser.add_argument(
        "--reset",
        action="store_true",
        default=True,
        help="پاک کردن کل دیتابیس و ساخت دمو از صفر (پیش‌فرض: فعال)",
    )
    parser.add_argument(
        "--keep-data",
        action="store_true",
        help="دادهٔ قبلی را نگه دار و فقط ردیف‌های [دمو] اضافه کن",
    )
    args = parser.parse_args()
    do_reset = not args.keep_data

    if not args.yes:
        if do_reset:
            print("هشدار: کل دیتابیس پاک می‌شود و دموی تمیز ساخته می‌شود.")
        else:
            print("دادهٔ قبلی می‌ماند؛ فقط ردیف‌های [دمو] اضافه می‌شوند.")
        ans = input("ادامه؟ (y/n): ").strip().lower()
        if ans not in ("y", "yes", "ب", "بله"):
            print("لغو شد.")
            return

    if do_reset:
        reset_database()

    result = generate()
    print_report(result)
    sys.exit(0 if result["ok"] else 1)


if __name__ == "__main__":
    main()
