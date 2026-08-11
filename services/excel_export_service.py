"""خروجی اکسل تمیز و راست‌چین (فارسی) برای مغازه.

نیازمند: openpyxl
  pip install openpyxl
"""

from __future__ import annotations

import logging
import os
from datetime import datetime

from services.invoice_service import InvoiceService
from services.person_service import PersonService
from services.product_service import ProductService
from services.report_service import ReportService
from services.account_service import AccountService
from services.cheque_service import ChequeService
from services.settings_service import SettingsService
from utils.constants import PAYMENT_TYPES, PAYMENT_LABELS_SHORT
from utils.helpers import format_price

logger = logging.getLogger(__name__)

STATUS_MAP = {
    "draft": "پیش‌نویس",
    "final": "نهایی",
    "canceled": "ابطال‌شده",
}
TYPE_MAP = {
    "sale": "فروش",
    "purchase": "خرید",
    "sale_return": "برگشت از فروش",
}


def _require_openpyxl():
    try:
        from openpyxl import Workbook
        from openpyxl.styles import Font, Alignment, Border, Side, PatternFill, NamedStyle
        from openpyxl.utils import get_column_letter
        return Workbook, Font, Alignment, Border, Side, PatternFill, get_column_letter
    except ImportError as e:
        raise ImportError(
            "کتابخانه openpyxl نصب نیست. در ترمینال بزنید:\n"
            "pip install openpyxl"
        ) from e


def _style_header_row(ws, col_count, Font, Alignment, Border, Side, PatternFill):
    thin = Border(
        left=Side(style="thin", color="B0B0B0"),
        right=Side(style="thin", color="B0B0B0"),
        top=Side(style="thin", color="B0B0B0"),
        bottom=Side(style="thin", color="B0B0B0"),
    )
    fill = PatternFill("solid", fgColor="1F4E79")
    font = Font(name="Tahoma", size=11, bold=True, color="FFFFFF")
    align = Alignment(horizontal="right", vertical="center", readingOrder=2)
    for col in range(1, col_count + 1):
        cell = ws.cell(1, col)
        cell.font = font
        cell.fill = fill
        cell.alignment = align
        cell.border = thin
    ws.row_dimensions[1].height = 22


def _style_body(ws, Font, Alignment, Border, Side, start_row=2):
    thin = Border(
        left=Side(style="thin", color="D0D0D0"),
        right=Side(style="thin", color="D0D0D0"),
        top=Side(style="thin", color="D0D0D0"),
        bottom=Side(style="thin", color="D0D0D0"),
    )
    font = Font(name="Tahoma", size=10)
    align_r = Alignment(horizontal="right", vertical="center", readingOrder=2)
    align_c = Alignment(horizontal="center", vertical="center")
    for row in ws.iter_rows(min_row=start_row, max_row=ws.max_row, max_col=ws.max_column):
        for cell in row:
            cell.font = font
            cell.border = thin
            # اعداد را وسط/راست، متن را راست
            if isinstance(cell.value, (int, float)) and not isinstance(cell.value, bool):
                cell.alignment = align_c
                cell.number_format = "#,##0"
            else:
                cell.alignment = align_r


def _autosize(ws, get_column_letter, min_w=10, max_w=36):
    for idx, col in enumerate(ws.columns, 1):
        length = 0
        for cell in col:
            val = "" if cell.value is None else str(cell.value)
            length = max(length, min(max_w, len(val) + 2))
        ws.column_dimensions[get_column_letter(idx)].width = max(min_w, length)


def _rtl_sheet(ws, title):
    ws.title = title[:31]
    ws.sheet_view.rightToLeft = True
    ws.sheet_view.showGridLines = True


def _write_sheet(wb, title, headers, rows, Font, Alignment, Border, Side, PatternFill, get_column_letter):
    ws = wb.create_sheet(title)
    _rtl_sheet(ws, title)
    for c, h in enumerate(headers, 1):
        ws.cell(1, c, h)
    for r, row in enumerate(rows, 2):
        for c, val in enumerate(row, 1):
            ws.cell(r, c, val)
    _style_header_row(ws, len(headers), Font, Alignment, Border, Side, PatternFill)
    if rows:
        _style_body(ws, Font, Alignment, Border, Side)
    _autosize(ws, get_column_letter)
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions
    return ws


class ExcelExportService:
    """خروجی اکسل چندبرگه‌ای از داده‌های اصلی مغازه."""

    @staticmethod
    def export_all(file_path: str) -> tuple[bool, str]:
        try:
            Workbook, Font, Alignment, Border, Side, PatternFill, get_column_letter = _require_openpyxl()
            wb = Workbook()
            # حذف شیت پیش‌فرض خالی
            default = wb.active
            wb.remove(default)

            store = SettingsService.get("store_name", "") or "فروشگاه"
            stamp = datetime.now().strftime("%Y/%m/%d %H:%M")

            # --- خلاصه ---
            summary_rows = [
                ["نام فروشگاه", store],
                ["تاریخ خروجی", stamp],
                ["تعداد کالا", len(ProductService.get_all())],
                ["تعداد اشخاص", len(PersonService.get_all())],
                ["تعداد فاکتور فروش", len(InvoiceService.get_all(invoice_type="sale"))],
                ["تعداد فاکتور خرید", len(InvoiceService.get_all(invoice_type="purchase"))],
                ["جمع مطالبات (طلب از مشتری)", Finance_safe_receivables()],
                ["جمع بدهی به تامین‌کننده", Finance_safe_payables()],
            ]
            _write_sheet(
                wb, "خلاصه",
                ["عنوان", "مقدار"],
                summary_rows,
                Font, Alignment, Border, Side, PatternFill, get_column_letter,
            )

            # --- کالاها ---
            products = ProductService.get_all()
            prod_rows = []
            for p in products:
                prod_rows.append([
                    p.id,
                    p.name,
                    int(p.buy_price or 0),
                    int(p.sell_price or 0),
                    int(p.stock or 0),
                    int(p.min_stock or 0),
                    getattr(p, "category_name", "") or "",
                ])
            _write_sheet(
                wb, "کالاها",
                ["کد", "نام کالا", "قیمت خرید", "قیمت فروش", "موجودی", "حداقل", "دسته‌بندی"],
                prod_rows,
                Font, Alignment, Border, Side, PatternFill, get_column_letter,
            )

            # --- اشخاص ---
            persons = PersonService.get_all()
            person_rows = []
            type_label = {"customer": "مشتری", "supplier": "تامین‌کننده", "both": "هر دو"}
            for pe in persons:
                person_rows.append([
                    pe.id,
                    pe.name,
                    type_label.get(pe.type, pe.type or ""),
                    pe.phone or "",
                    pe.email or "",
                    pe.address or "",
                ])
            _write_sheet(
                wb, "اشخاص",
                ["کد", "نام", "نوع", "تلفن", "ایمیل", "آدرس"],
                person_rows,
                Font, Alignment, Border, Side, PatternFill, get_column_letter,
            )

            # --- فاکتورها ---
            inv_rows = []
            for inv_type in ("sale", "purchase", "sale_return"):
                for inv in InvoiceService.get_all(invoice_type=inv_type):
                    remaining = max(0, (inv.final_amount or 0) - (inv.paid_amount or 0))
                    pay = PAYMENT_TYPES.get(inv.payment_type) or PAYMENT_LABELS_SHORT.get(
                        inv.payment_type, inv.payment_type or "—"
                    )
                    inv_rows.append([
                        inv.code,
                        TYPE_MAP.get(inv.type, inv.type),
                        inv.date or "",
                        inv.customer_name or "",
                        int(inv.total_amount or 0),
                        int(inv.discount or 0),
                        int(inv.tax_amount or 0),
                        int(inv.final_amount or 0),
                        int(inv.paid_amount or 0),
                        int(remaining),
                        pay,
                        STATUS_MAP.get(inv.status, inv.status or ""),
                        inv.description or "",
                    ])
            _write_sheet(
                wb, "فاکتورها",
                [
                    "شماره", "نوع", "تاریخ", "طرف‌حساب",
                    "جمع", "تخفیف", "مالیات", "نهایی",
                    "پرداخت‌شده", "مانده", "نوع پرداخت", "وضعیت", "توضیحات",
                ],
                inv_rows,
                Font, Alignment, Border, Side, PatternFill, get_column_letter,
            )

            # --- بدهکاران ---
            debtors = ReportService.debtors(limit=500)
            deb_rows = [[d.get("name", ""), int(d.get("invoice_count") or 0), int(d.get("debt") or 0)] for d in debtors]
            _write_sheet(
                wb, "بدهکاران",
                ["نام مشتری", "تعداد فاکتور", "مانده بدهی"],
                deb_rows,
                Font, Alignment, Border, Side, PatternFill, get_column_letter,
            )

            # --- حساب‌ها ---
            acc_rows = []
            for acc in AccountService.get_all():
                acc_rows.append([
                    acc["id"],
                    acc["name"],
                    AccountService.TYPE_LABELS.get(acc["type"], acc["type"]),
                    int(acc.get("balance") or 0),
                    acc.get("description") or "",
                ])
            _write_sheet(
                wb, "حساب‌ها",
                ["کد", "نام حساب", "نوع", "موجودی", "توضیحات"],
                acc_rows,
                Font, Alignment, Border, Side, PatternFill, get_column_letter,
            )

            # --- چک‌ها ---
            chq_rows = []
            dir_map = {"received": "دریافتی", "issued": "صادره"}
            st_map = {
                "pending": "در انتظار",
                "passed": "وصول‌شده",
                "bounced": "برگشتی",
                "canceled": "لغو",
            }
            for ch in ChequeService.get_all():
                chq_rows.append([
                    ch.get("cheque_number") or "",
                    dir_map.get(ch.get("direction"), ch.get("direction") or ""),
                    ch.get("person_name") or "",
                    int(ch.get("amount") or 0),
                    ch.get("due_date") or "",
                    ch.get("bank_name") or "",
                    st_map.get(ch.get("status"), ch.get("status") or ""),
                    ch.get("description") or "",
                ])
            _write_sheet(
                wb, "چک‌ها",
                ["شماره چک", "جهت", "طرف‌حساب", "مبلغ", "سررسید", "بانک", "وضعیت", "توضیحات"],
                chq_rows,
                Font, Alignment, Border, Side, PatternFill, get_column_letter,
            )

            # اطمینان از پوشه
            folder = os.path.dirname(os.path.abspath(file_path))
            if folder:
                os.makedirs(folder, exist_ok=True)

            wb.save(file_path)
            return True, file_path
        except ImportError as e:
            return False, str(e)
        except Exception as e:
            logger.exception("Excel export failed")
            return False, f"خطا در خروجی اکسل: {e}"


def Finance_safe_receivables():
    try:
        from services.finance_service import FinanceService
        return int(FinanceService.get_receivables() or 0)
    except Exception:
        return 0


def Finance_safe_payables():
    try:
        from services.finance_service import FinanceService
        return int(FinanceService.get_payables() or 0)
    except Exception:
        return 0
