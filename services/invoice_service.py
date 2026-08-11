import logging

from database.connection import db_session
from database.models import Invoice, InvoiceItem, Product
from services.product_service import ProductService
from services.invoice_calculator import InvoiceCalculator
from services.account_service import AccountService
from services.cheque_service import ChequeService
from services.audit_service import AuditService
from utils.events import events
from utils.constants import IMMEDIATE_PAYMENT_TYPES

logger = logging.getLogger(__name__)


def _stock_sign(invoice_type):
    """فروش موجودی را کم می‌کند؛ خرید و برگشت از فروش موجودی را زیاد می‌کند."""
    if invoice_type == 'sale':
        return -1
    return 1  # purchase, sale_return, ...


def _account_sign(invoice_type):
    """فروش پول به حساب ما وارد می‌کند، خرید پول از حساب ما خارج می‌کند."""
    return 1 if invoice_type == 'sale' else -1


class InvoiceService:
    """
    سرویس مدیریت فاکتور فروش/خرید.

    مهم‌ترین نکتهٔ معماری این فایل: create_invoice، update_invoice و delete
    هرکدام دقیقاً یک `with db_session() as cursor:` باز می‌کنند و همان
    cursor مشترک را به تمام عملیات وابسته (ذخیرهٔ فاکتور، اقلام، موجودی
    انبار، موجودی حساب، ثبت چک) پاس می‌دهند. یعنی کل عملیات یک Transaction
    واحد و اتمیک است: یا همه با هم commit می‌شوند، یا (در صورت بروز هر
    خطایی) همه با هم rollback می‌شوند و هیچ داده‌ی نصفه‌کاره‌ای در دیتابیس
    باقی نمی‌ماند. پیش‌تر هرکدام از این عملیات Connection جداگانه‌ی خودش
    را باز می‌کرد که هم باعث ناهم‌زمانی داده (مثلاً موجودی کم می‌شد ولی
    فاکتور ذخیره نمی‌شد) و هم باعث قفل‌شدن دیتابیس می‌شد.
    """

    @staticmethod
    def get_all(invoice_type=None):
        try:
            return Invoice.get_all(type=invoice_type)
        except Exception:
            logger.exception("Error in InvoiceService.get_all")
            return []

    @staticmethod
    def get_by_id(invoice_id):
        try:
            return Invoice.get_by_id(invoice_id)
        except Exception:
            logger.exception("Error in InvoiceService.get_by_id")
            return None

    @staticmethod
    def get_by_code(code):
        try:
            return Invoice.get_by_code(code)
        except Exception:
            logger.exception("Error in InvoiceService.get_by_code")
            return None

    @staticmethod
    def search(keyword, invoice_type=None):
        try:
            return Invoice.search(keyword, type=invoice_type)
        except Exception:
            logger.exception("Error in InvoiceService.search")
            return []

    @staticmethod
    def _revert_stock(invoice, cursor):
        """خنثی کردن اثر اقلام فعلی فاکتور روی موجودی (قبل از حذف/ویرایش)."""
        sign = _stock_sign(invoice.type)
        for item in InvoiceItem.get_by_invoice(invoice.id, cursor=cursor):
            ProductService.adjust_stock(item.product_id, -sign * item.quantity, cursor=cursor)

    @staticmethod
    def _revert_settlement(invoice, cursor):
        """خنثی کردن اثر تسویهٔ قبلی فاکتور روی موجودی حساب (قبل از حذف/ویرایش)."""
        if invoice.payment_type in IMMEDIATE_PAYMENT_TYPES and invoice.account_id and invoice.paid_amount:
            sign = _account_sign(invoice.type)
            AccountService.record_transaction(
                invoice.account_id, -sign * invoice.paid_amount, "invoice_reversal",
                f"خنثی‌سازی تسویهٔ فاکتور {invoice.code} (ویرایش/حذف)",
                invoice_id=invoice.id, cursor=cursor,
            )

    @staticmethod
    def _validate_settlement(payment_type, account_id, paid_amount, final_amount, cheque_info=None):
        """قوانین پرداخت — لایه سرویس (نه فقط UI)."""
        paid = int(paid_amount or 0)
        final = int(final_amount or 0)
        if paid < 0:
            raise ValueError("مبلغ پرداخت نمی‌تواند منفی باشد")
        if paid > final:
            raise ValueError(
                f"مبلغ پرداخت ({paid:,}) بیشتر از مبلغ نهایی ({final:,}) است"
            )
        ptype = payment_type or "cash"
        if ptype == "credit":
            if paid != 0:
                raise ValueError("برای نسیه، مبلغ پرداخت باید صفر باشد")
            return
        if ptype in IMMEDIATE_PAYMENT_TYPES:
            if paid > 0 and not account_id:
                raise ValueError("برای پرداخت نقدی/کارتخوان/کارت باید حساب انتخاب شود")
            return
        if ptype == "cheque":
            if not cheque_info or not str(cheque_info.get("cheque_number") or "").strip():
                raise ValueError("برای پرداخت چکی، شماره چک الزامی است")
            if paid <= 0:
                raise ValueError("مبلغ چک باید بیشتر از صفر باشد")
            return

    @staticmethod
    def _apply_settlement(invoice, payment_type, account_id, paid_amount, cheque_info, cursor):
        InvoiceService._validate_settlement(
            payment_type, account_id, paid_amount, invoice.final_amount, cheque_info
        )
        invoice.payment_type = payment_type
        invoice.account_id = account_id
        invoice.paid_amount = paid_amount
        invoice.save(cursor=cursor)

        if payment_type in IMMEDIATE_PAYMENT_TYPES and account_id and paid_amount:
            sign = _account_sign(invoice.type)
            person_label = "از" if invoice.type == "sale" else "به"
            AccountService.record_transaction(
                account_id, sign * paid_amount, "invoice_payment",
                f"تسویهٔ فاکتور {invoice.code} {person_label} {invoice.customer_name}",
                invoice_id=invoice.id, cursor=cursor,
            )
        elif payment_type == 'cheque' and cheque_info:
            direction = 'received' if invoice.type == 'sale' else 'issued'
            ChequeService.create(
                direction=direction,
                person_id=invoice.customer_id,
                person_name=invoice.customer_name,
                amount=cheque_info.get('amount', paid_amount),
                due_date=cheque_info.get('due_date', ''),
                cheque_number=cheque_info.get('cheque_number', ''),
                bank_name=cheque_info.get('bank_name', ''),
                account_id=account_id,
                invoice_id=invoice.id,
                description=f"چک فاکتور {invoice.code}",
                cursor=cursor,
            )

    @staticmethod
    def delete(invoice_id, username=None):
        try:
            invoice = Invoice.get_by_id(invoice_id)
            if not invoice:
                return False, "فاکتور پیدا نشد!"
            if invoice.status != 'draft':
                return False, "امکان حذف این فاکتور وجود ندارد!"

            with db_session(commit=False) as c:
                c.execute("SELECT COUNT(*) FROM cheques WHERE invoice_id=? AND status='pending'", (invoice.id,))
                pending_cheques = c.fetchone()[0]
            if pending_cheques:
                return False, "این فاکتور چک در انتظار وصول دارد؛ ابتدا چک را لغو یا مدیریت کنید."

            with db_session() as cursor:
                InvoiceService._revert_stock(invoice, cursor)
                InvoiceService._revert_settlement(invoice, cursor)
                invoice.delete(cursor=cursor)

            AuditService.log(username, "delete", "فاکتور", f"حذف فاکتور {invoice.code} ({invoice.final_amount} تومان)")
            events.invoice_changed.emit()
            events.product_changed.emit()
            events.account_changed.emit()
            return True, "فاکتور با موفقیت حذف شد!"
        except Exception as e:
            logger.exception("Error in InvoiceService.delete")
            return False, f"خطا در حذف: {str(e)}"

    @staticmethod
    def cancel_invoice(invoice_id, username=None, reason=""):
        """ابطال فاکتور نهایی/پیش‌نویس (الگوی سپیدار/هلو برای مغازه).

        - سند حذف نمی‌شود؛ وضعیت «canceled» می‌شود
        - موجودی کالا برمی‌گردد
        - اثر تسویه نقدی/کارتخوان/... روی حساب خنثی می‌شود
        - چک‌های pending مرتبط لغو می‌شوند
        - اگر چک وصول‌شده (passed) داشته باشد، ابطال مسدود است
        """
        try:
            invoice = Invoice.get_by_id(invoice_id)
            if not invoice:
                return False, "فاکتور پیدا نشد!"
            if invoice.status == "canceled":
                return False, "این فاکتور قبلاً ابطال شده است."
            if invoice.status not in ("final", "draft"):
                return False, "فقط فاکتور پیش‌نویس یا نهایی قابل ابطال است."

            # چک‌های مرتبط
            with db_session(commit=False) as c:
                c.execute(
                    "SELECT id, status FROM cheques WHERE invoice_id=?",
                    (invoice.id,),
                )
                cheques = c.fetchall()
            passed = [r for r in cheques if r[1] == "passed"]
            if passed:
                return False, (
                    "این فاکتور چک وصول‌شده دارد. ابتدا وضعیت چک را اصلاح کنید، "
                    "سپس ابطال کنید."
                )

            with db_session() as cursor:
                # موجودی
                InvoiceService._revert_stock(invoice, cursor)
                # تسویه نقدی/بانکی
                InvoiceService._revert_settlement(invoice, cursor)
                # لغو چک‌های در انتظار / برگشتی مرتبط (بدون دست زدن به passed)
                for cid, st in cheques:
                    if st in ("pending", "bounced"):
                        cursor.execute(
                            "UPDATE cheques SET status='canceled' WHERE id=?",
                            (cid,),
                        )
                # خود فاکتور
                note = (invoice.description or "").strip()
                extra = f" [ابطال توسط {username or '-'}]"
                if reason:
                    extra += f" دلیل: {reason}"
                invoice.description = (note + extra).strip()
                invoice.status = "canceled"
                invoice.paid_amount = 0
                invoice.save(cursor=cursor)

            AuditService.log(
                username, "cancel", "فاکتور",
                f"ابطال فاکتور {invoice.code} مبلغ {invoice.final_amount} — {reason or 'بدون توضیح'}",
            )
            events.invoice_changed.emit()
            events.product_changed.emit()
            events.account_changed.emit()
            events.cheque_changed.emit()
            return True, f"فاکتور {invoice.code} ابطال شد. موجودی و تسویه برگردانده شد."
        except Exception as e:
            logger.exception("Error in InvoiceService.cancel_invoice")
            return False, f"خطا در ابطال: {str(e)}"


    @staticmethod
    def create_invoice(customer_id, customer_name, date, description, items,
                        discount=0, invoice_type='sale', tax_amount=0,
                        payment_type='cash', account_id=None, paid_amount=0,
                        cheque_info=None, username=None, finalize=True):
        """ثبت فاکتور اتمیک: اقلام + موجودی + تسویه + (اختیاری) نهایی در یک تراکنش.

        finalize=True (پیش‌فرض مغازه): status از همان ابتدا final می‌شود.
        اگر هر مرحله خطا بدهد کل تراکنش rollback می‌شود.
        """
        with db_session() as cursor:
            total = InvoiceCalculator.calculate_total(items)
            final = InvoiceCalculator.calculate_final(total, discount, tax_amount)

            # اعتبارسنجی قبل از هر تغییر
            InvoiceService._validate_settlement(
                payment_type, account_id, paid_amount, final, cheque_info
            )

            invoice = Invoice()
            invoice.customer_id = customer_id
            invoice.customer_name = customer_name
            invoice.date = date
            invoice.description = description
            invoice.total_amount = total
            invoice.discount = discount
            invoice.tax_amount = tax_amount
            invoice.final_amount = final
            invoice.status = 'final' if finalize else 'draft'
            invoice.type = invoice_type

            invoice_id = invoice.save(cursor=cursor)

            sign = _stock_sign(invoice_type)
            for item in items:
                if not getattr(item, 'product_id', None):
                    raise ValueError('کالای انتخاب شده نامعتبر است')
                item.invoice_id = invoice_id
                if invoice_type == 'sale':
                    product = Product.get_by_id(item.product_id, cursor=cursor)
                    item.cost_price = product.buy_price if product else 0
                else:
                    item.cost_price = item.unit_price
                item.save(cursor=cursor)
                ProductService.adjust_stock(item.product_id, sign * item.quantity, cursor=cursor)

            InvoiceService._apply_settlement(invoice, payment_type, account_id, paid_amount, cheque_info, cursor)

        type_label = {'sale': 'فروش', 'purchase': 'خرید', 'sale_return': 'برگشت فروش'}.get(
            invoice_type, invoice_type
        )
        AuditService.log(
            username, "create", "فاکتور",
            f"ثبت فاکتور {invoice.code} ({type_label}) "
            f"به مبلغ {final} تومان برای {customer_name}"
            + (" — نهایی" if finalize else " — پیش‌نویس")
        )
        events.invoice_changed.emit()
        events.product_changed.emit()
        events.account_changed.emit()
        events.cheque_changed.emit()
        return invoice

    @staticmethod
    def update_invoice(invoice, customer_id, customer_name, date, description,
                        items, discount=0, tax_amount=0, payment_type=None,
                        account_id=None, paid_amount=None, cheque_info=None, username=None):
        """ویرایش یک فاکتور پیش‌نویس با اصلاح صحیح موجودی انبار و تسویه حساب،
        همه در یک تراکنش واحد (اتمیک)."""
        if invoice.status != 'draft':
            raise ValueError("فقط فاکتور پیش‌نویس قابل ویرایش است")

        with db_session() as cursor:
            sign = _stock_sign(invoice.type)

            for old_item in InvoiceItem.get_by_invoice(invoice.id, cursor=cursor):
                ProductService.adjust_stock(old_item.product_id, -sign * old_item.quantity, cursor=cursor)
                old_item.delete(cursor=cursor)

            InvoiceService._revert_settlement(invoice, cursor)

            total = InvoiceCalculator.calculate_total(items)
            final = InvoiceCalculator.calculate_final(total, discount, tax_amount)

            invoice.customer_id = customer_id
            invoice.customer_name = customer_name
            invoice.date = date
            invoice.description = description
            invoice.total_amount = total
            invoice.discount = discount
            invoice.tax_amount = tax_amount
            invoice.final_amount = final
            invoice.save(cursor=cursor)

            for item in items:
                if not getattr(item, 'product_id', None):
                    raise ValueError('کالای انتخاب شده نامعتبر است')
                item.id = None
                item.invoice_id = invoice.id
                if invoice.type == 'sale':
                    product = Product.get_by_id(item.product_id, cursor=cursor)
                    item.cost_price = product.buy_price if product else 0
                else:
                    item.cost_price = item.unit_price
                item.save(cursor=cursor)
                ProductService.adjust_stock(item.product_id, sign * item.quantity, cursor=cursor)

            final_payment_type = payment_type if payment_type is not None else invoice.payment_type
            final_account_id = account_id if account_id is not None else invoice.account_id
            final_paid_amount = paid_amount if paid_amount is not None else invoice.paid_amount
            InvoiceService._apply_settlement(invoice, final_payment_type, final_account_id,
                                              final_paid_amount, cheque_info, cursor)
            # ویرایش پیش‌نویس در مسیر مغازه → نهایی در همان تراکنش
            if invoice.status == 'draft':
                invoice.status = 'final'
                invoice.save(cursor=cursor)

        AuditService.log(username, "update", "فاکتور", f"ویرایش فاکتور {invoice.code}")
        events.invoice_changed.emit()
        events.product_changed.emit()
        events.account_changed.emit()
        events.cheque_changed.emit()
        return invoice

    @staticmethod
    def finalize_invoice(invoice_id, username=None):
        try:
            invoice = Invoice.get_by_id(invoice_id)
            if invoice and invoice.status == 'draft':
                invoice.status = 'final'
                invoice.save()
                AuditService.log(username, "status_change", "فاکتور", f"نهایی‌سازی فاکتور {invoice.code}")
                events.invoice_changed.emit()
                return True, "فاکتور نهایی شد!"
            return False, "امکان نهایی‌سازی وجود ندارد!"
        except Exception as e:
            logger.exception("Error in InvoiceService.finalize_invoice")
            return False, f"خطا در نهایی‌سازی: {str(e)}"

    @staticmethod
    def load_items(invoice_id):
        try:
            return InvoiceItem.get_by_invoice(invoice_id)
        except Exception:
            logger.exception("Error in InvoiceService.load_items")
            return []

    @staticmethod
    def create_sale_return(original_invoice_id, username=None):
        """برگشت کامل از فاکتور فروش نهایی — موجودی برمی‌گردد."""
        from database.models.invoice_item import InvoiceItem
        original = InvoiceService.get_by_id(original_invoice_id)
        if not original or original.type != 'sale' or original.status != 'final':
            return False, "فقط فاکتور فروش نهایی قابل برگشت است"
        items_src = InvoiceService.load_items(original_invoice_id)
        if not items_src:
            return False, "فاکتور قلم ندارد"
        items = []
        for it in items_src:
            items.append(InvoiceItem(
                product_id=it.product_id,
                product_name=it.product_name,
                quantity=it.quantity,
                unit_price=it.unit_price,
                total_price=it.total_price,
            ))
        try:
            # اگر فروش اصلی نقدی/کارتخوان بوده، برگشت همان مبلغ را از حساب کم می‌کند.
            # اگر نسیه بوده، فقط طلب مشتری کم می‌شود (payment_type=credit، paid=0).
            orig_pay = original.payment_type or 'credit'
            if orig_pay in IMMEDIATE_PAYMENT_TYPES and original.paid_amount and original.account_id:
                ret_pay = orig_pay
                ret_paid = original.paid_amount
                ret_acc = original.account_id
            else:
                ret_pay = 'credit'
                ret_paid = 0
                ret_acc = None

            inv = InvoiceService.create_invoice(
                customer_id=original.customer_id,
                customer_name=original.customer_name,
                date=original.date,
                description=f"برگشت از فاکتور {original.code}",
                items=items,
                discount=original.discount or 0,
                tax_amount=original.tax_amount or 0,
                payment_type=ret_pay,
                account_id=ret_acc,
                paid_amount=ret_paid,
                cheque_info=None,
                username=username,
                invoice_type='sale_return',
                finalize=True,
            )
            return True, inv
        except Exception as e:
            logger.exception("Error in create_sale_return")
            return False, str(e)

