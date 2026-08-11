"""چاپ فاکتور — قالب HTML کاربر + داده از پایگاه."""

from __future__ import annotations

import logging
import os
import tempfile
import webbrowser

from PyQt6.QtCore import QUrl
from PyQt6.QtGui import QDesktopServices

from services.settings_service import SettingsService
from services.invoice_service import InvoiceService
from services.person_service import PersonService

logger = logging.getLogger(__name__)


def _fa(s) -> str:
    if s is None:
        return ""
    return str(s).translate(str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹"))


def _money(n) -> str:
    try:
        v = int(round(float(n or 0)))
    except Exception:
        v = 0
    return _fa(f"{v:,}")


def _esc(s) -> str:
    return (
        str(s or "")
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def _font_face_css() -> str:
    base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    reg = os.path.join(base, "fonts", "Vazirmatn-Regular.ttf")
    bold = os.path.join(base, "fonts", "Vazirmatn-Bold.ttf")
    parts = []
    for path, weight in ((reg, "normal"), (bold, "bold")):
        if os.path.exists(path):
            p = os.path.abspath(path).replace("\\", "/")
            if not p.startswith("/"):
                p = "/" + p
            url = "file://" + p
            parts.append(
                f"@font-face{{font-family:'VazirPrint';src:url('{url}');font-weight:{weight};}}"
            )
    return "\n".join(parts)


def build_invoice_html(invoice, items) -> str:
    store_name = (
        SettingsService.get("store_name", "")
        or SettingsService.get("company_name", "")
        or "فروشگاه"
    )
    store_phone = SettingsService.get("store_phone", "") or ""
    store_address = SettingsService.get("store_address", "") or ""
    notes_raw = SettingsService.get("invoice_notes", "") or (
        "گارانتی محصولات به عهده شرکت گارانتی می‌باشد و فروشگاه مسئولیتی ندارد.\n"
        "موارد فوق در فاکتور به طور صحیح و سالم تست و تحویل مشتری گردید."
    )
    logo_path = SettingsService.get("store_logo_path", "") or ""

    title = {
        "sale": "فاکتور فروش",
        "purchase": "فاکتور خرید",
        "sale_return": "برگشت از فروش",
    }.get(getattr(invoice, "type", "sale"), "فاکتور")

    buyer_name = getattr(invoice, "customer_name", "") or ""
    buyer_phone = ""
    buyer_address = ""
    if getattr(invoice, "customer_id", None):
        try:
            person = PersonService.get_by_id(invoice.customer_id)
            if person:
                buyer_phone = getattr(person, "phone", "") or ""
                buyer_address = getattr(person, "address", "") or ""
        except Exception:
            pass

    if getattr(invoice, "type", "") == "purchase":
        seller_name = buyer_name or "—"
        seller_phone = buyer_phone
        seller_addr = buyer_address
        buyer_name = store_name
        buyer_phone = store_phone
        buyer_addr = store_address
    else:
        seller_name = store_name
        seller_phone = store_phone
        seller_addr = store_address
        buyer_addr = buyer_address

    code = _fa(getattr(invoice, "code", "") or "")
    date = _fa(getattr(invoice, "date", "") or "")
    phone_s = _fa(seller_phone) if seller_phone else "—"
    phone_b = _fa(buyer_phone) if buyer_phone else "—"
    addr_s = seller_addr or "—"
    addr_b = buyer_addr or "—"

    if getattr(invoice, "type", "") != "purchase":
        buyer_label = buyer_name or "—"
    else:
        buyer_label = buyer_name or "—"

    # rows — همه اقلام (حتی هزاران ردیف)؛ اگر کم بود تا ۸ ردیف خالی
    rows = []
    n_items = len(items)
    n_rows = max(n_items, 8)
    for i in range(n_rows):
        if i < n_items:
            it = items[i]
            name = _esc(getattr(it, "product_name", "") or "")
            qty = _fa(str(int(getattr(it, "quantity", 0) or 0)))
            unit = _money(getattr(it, "unit_price", 0))
            total = _money(getattr(it, "total_price", 0))
            rows.append(
                f"""<tr>
                    <td class="col-num">{_fa(str(i+1))}</td>
                    <td class="col-desc">{name}</td>
                    <td class="col-qty">{qty}</td>
                    <td class="col-price">{unit}</td>
                    <td class="col-total">{total}</td>
                </tr>"""
            )
        else:
            rows.append(
                f"""<tr class="empty-row">
                    <td class="col-num">{_fa(str(i+1))}</td>
                    <td class="col-desc">-</td>
                    <td class="col-qty">-</td>
                    <td class="col-price">-</td>
                    <td class="col-total">-</td>
                </tr>"""
            )
    rows_html = "\n".join(rows)

    # لوگو از تنظیمات
    if logo_path and os.path.exists(logo_path):
        p = os.path.abspath(logo_path).replace("\\", "/")
        if not p.startswith("/"):
            p = "/" + p
        logo_html = f'<img class="logo-img" src="file://{p}" alt="logo"/>'
    else:
        logo_html = '<div class="logo-ph">لوگو</div>'


    total_amount = _money(getattr(invoice, "total_amount", 0))
    tax_amount = _money(getattr(invoice, "tax_amount", 0))
    discount = _money(getattr(invoice, "discount", 0))
    final_amount = _money(getattr(invoice, "final_amount", 0))
    paid = float(getattr(invoice, "paid_amount", 0) or 0)
    final = float(getattr(invoice, "final_amount", 0) or 0)
    remain = _money(max(0.0, final - paid))

    notes_html = "".join(
        f'<div class="note-item"><span class="bullet">•</span><span>{_esc(ln.strip())}</span></div>'
        for ln in notes_raw.splitlines() if ln.strip()
    )

    font_css = _font_face_css()

    html = f"""<!DOCTYPE html>
<html lang="fa" dir="rtl">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{_esc(title)} - {_esc(code)}</title>
    <style>
        {font_css}
        * {{
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }}
        body {{
            background: #e6e9f0;
            display: flex;
            justify-content: center;
            align-items: flex-start;
            min-height: 100vh;
            padding: 8px;
            font-family: 'VazirPrint', 'IRANSans', 'Tahoma', 'Arial', sans-serif;
        }}
        .invoice-container {{
            width: 210mm;
            min-height: 297mm;
            background: #ffffff;
            border-radius: 12px;
            box-shadow: 0 12px 35px rgba(0, 0, 0, 0.15);
            padding: 8mm 12mm 10mm 12mm;
            display: flex;
            flex-direction: column;
        }}
        .invoice-header {{
            display: grid;
            grid-template-columns: 56px 1fr 56px;
            align-items: center;
            border-bottom: 3px solid #2c3e50;
            padding-bottom: 6px;
            margin-bottom: 8px;
            gap: 8px;
        }}
        .logo-img {{
            width: 52px;
            height: 52px;
            object-fit: contain;
            border-radius: 8px;
        }}
        .logo-ph {{
            width: 52px;
            height: 52px;
            border: 1px dashed #b0b8c8;
            border-radius: 8px;
            display: flex;
            align-items: center;
            justify-content: center;
            color: #9aa3b5;
            font-size: 11px;
        }}
        .invoice-title {{
            font-size: 24px;
            font-weight: 700;
            color: #1a2636;
            letter-spacing: 1px;
            text-align: center;
        }}
        .info-grid {{
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 6px 24px;
            margin-bottom: 8px;
            padding-bottom: 8px;
            border-bottom: 2px dashed #d0d7e2;
        }}
        .info-item {{
            display: flex;
            align-items: baseline;
            gap: 6px;
            font-size: 14px;
            line-height: 1.8;
        }}
        .info-item .label {{
            font-weight: 700;
            color: #2c3e50;
            min-width: 110px;
            white-space: nowrap;
        }}
        .info-item .value {{
            color: #0b1c2e;
            font-weight: 500;
            border-bottom: 1px solid #dbe1ec;
            padding: 0 8px;
            flex: 1;
        }}
        .buyer-section {{
            background: #f8faff;
            padding: 8px 12px;
            border-radius: 8px;
            margin-bottom: 8px;
            border: 1px solid #e0e7f0;
        }}
        .buyer-title {{
            font-weight: 700;
            font-size: 15px;
            color: #1a2636;
            margin-bottom: 6px;
        }}
        .buyer-info {{
            display: flex;
            gap: 20px;
            flex-wrap: wrap;
        }}
        .buyer-info .field {{
            display: flex;
            align-items: baseline;
            gap: 6px;
            font-size: 14px;
        }}
        .buyer-info .field .label {{
            font-weight: 600;
            color: #2c3e50;
            white-space: nowrap;
        }}
        .buyer-info .field .value {{
            border-bottom: 1px solid #dbe1ec;
            padding: 0 6px;
            min-width: 120px;
        }}
        .currency-note {{
            text-align: center;
            font-size: 13px;
            color: #4a5a72;
            margin: 4px 0 6px 0;
            font-weight: 600;
        }}
        .items-table {{
            width: 100%;
            border-collapse: collapse;
            margin: 4px 0 8px 0;
            font-size: 12.5px;
        }}
        .items-table thead {{ display: table-header-group; }}
        .items-table tr {{ page-break-inside: avoid; }}
        .items-table th {{
            background: #2c3e50;
            color: #ffffff;
            font-weight: 700;
            padding: 5px 4px;
            border: 1px solid #1a2636;
            text-align: center;
        }}
        .items-table td {{
            border: 1px solid #d5deec;
            padding: 4px 3px;
            text-align: center;
            background-color: #ffffff;
        }}
        .items-table .col-num {{ width: 8%; font-weight: 600; color: #1a2636; }}
        .items-table .col-desc {{ width: 38%; text-align: right; padding-right: 10px; }}
        .items-table .col-qty {{ width: 14%; }}
        .items-table .col-price {{ width: 18%; }}
        .items-table .col-total {{ width: 22%; font-weight: 600; }}
        .items-table .empty-row td {{ color: #a0b0c8; font-size: 12px; }}
        .notes-section {{
            margin: 6px 0 8px 0;
            padding: 6px 10px;
            background: #f8faff;
            border-radius: 6px;
            border: 1px solid #e0e7f0;
        }}
        .notes-section .note-item {{
            font-size: 12px;
            color: #2c3e50;
            line-height: 1.8;
            display: flex;
            align-items: baseline;
            gap: 6px;
        }}
        .notes-section .note-item .bullet {{
            font-weight: 700;
            color: #1a2636;
        }}
        .summary-grid {{
            display: grid;
            grid-template-columns: 1fr 1fr 1fr;
            gap: 10px;
            margin: 4px 0 10px 0;
            padding: 6px 0;
            border-top: 2px solid #2c3e50;
            border-bottom: 2px solid #2c3e50;
        }}
        .summary-item {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            padding: 4px 8px;
            font-size: 14px;
            border-bottom: 1px dashed #dce3ef;
        }}
        .summary-item:last-child {{ border-bottom: none; }}
        .summary-item .label {{ font-weight: 700; color: #2c3e50; }}
        .summary-item .value {{ font-weight: 600; color: #0b1c2e; }}
        .summary-total {{ font-size: 16px; font-weight: 700; color: #1a2636; }}
        .signature-section {{
            display: flex;
            justify-content: space-between;
            margin-top: 10px;
            padding-top: 10px;
            border-top: 2px dashed #d0d7e2;
        }}
        .signature-box {{
            text-align: center;
            min-width: 180px;
        }}
        .signature-box .label {{
            font-weight: 700;
            color: #2c3e50;
            font-size: 14px;
            margin-bottom: 22px;
            display: block;
        }}
        .signature-box .line {{
            border-top: 2px solid #2c3e50;
            width: 100%;
            margin-top: 4px;
        }}
        .print-bar {{
            position: fixed;
            top: 12px;
            left: 12px;
            z-index: 99;
            display: flex;
            gap: 8px;
        }}
        .print-bar button {{
            background: #2c3e50;
            color: #fff;
            border: none;
            border-radius: 8px;
            padding: 10px 18px;
            font-family: inherit;
            font-size: 14px;
            font-weight: 700;
            cursor: pointer;
        }}
        .print-bar button:hover {{ background: #1a2636; }}
        @media print {{
            body {{ background: white; padding: 0; margin: 0; }}
            .print-bar {{ display: none !important; }}
            .invoice-container {{
                width: 100%;
                min-height: 100vh;
                border-radius: 0;
                box-shadow: none;
                padding: 6mm 10mm;
            }}
            .items-table td {{ background-color: #fff; }}
        }}
    </style>
</head>
<body>
    <div class="print-bar">
        <button onclick="window.print()">چاپ / ذخیره PDF</button>
    </div>
    <div class="invoice-container">
        <div class="invoice-header">
            <div>{logo_html}</div>
            <h1 class="invoice-title">{_esc(title)}</h1>
            <div></div>
        </div>

        <div class="info-grid">
            <div class="info-item">
                <span class="label">فروشنده:</span>
                <span class="value">{_esc(seller_name)}</span>
            </div>
            <div class="info-item">
                <span class="label">شماره فاکتور:</span>
                <span class="value">{_esc(code)}</span>
            </div>
            <div class="info-item">
                <span class="label">تلفن:</span>
                <span class="value">{_esc(phone_s)}</span>
            </div>
            <div class="info-item">
                <span class="label">تاریخ:</span>
                <span class="value">{_esc(date)}</span>
            </div>
            <div class="info-item" style="grid-column: span 2;">
                <span class="label">آدرس:</span>
                <span class="value">{_esc(addr_s)}</span>
            </div>
        </div>

        <div class="buyer-section">
            <div class="buyer-title">مشخصات خریدار:</div>
            <div class="buyer-info">
                <div class="field">
                    <span class="label">آقای / خانم / شرکت:</span>
                    <span class="value">{_esc(buyer_label)}</span>
                </div>
                <div class="field">
                    <span class="label">تلفن:</span>
                    <span class="value">{_esc(phone_b)}</span>
                </div>
                <div class="field">
                    <span class="label">آدرس:</span>
                    <span class="value">{_esc(addr_b)}</span>
                </div>
            </div>
        </div>

        <div class="currency-note">کلیه قیمت‌ها به تومان می‌باشد</div>

        <table class="items-table">
            <thead>
                <tr>
                    <th class="col-num">#</th>
                    <th class="col-desc">شرح کالا / خدمات</th>
                    <th class="col-qty">تعداد</th>
                    <th class="col-price">قیمت واحد</th>
                    <th class="col-total">قیمت کل</th>
                </tr>
            </thead>
            <tbody>
                {rows_html}
            </tbody>
        </table>

        <div class="notes-section">
            {notes_html}
        </div>

        <div class="summary-grid">
            <div class="summary-item">
                <span class="label">جمع کل:</span>
                <span class="value">{total_amount}</span>
            </div>
            <div class="summary-item">
                <span class="label">مالیات:</span>
                <span class="value">{tax_amount}</span>
            </div>
            <div class="summary-item">
                <span class="label">تخفیف:</span>
                <span class="value">{discount}</span>
            </div>
            <div class="summary-item summary-total">
                <span class="label">مبلغ پرداختی:</span>
                <span class="value">{final_amount}</span>
            </div>
            <div class="summary-item">
                <span class="label">مانده:</span>
                <span class="value">{remain}</span>
            </div>
        </div>

        <div class="signature-section">
            <div class="signature-box">
                <span class="label">مهر و امضای فروشنده</span>
                <div class="line"></div>
            </div>
            <div class="signature-box">
                <span class="label">امضا خریدار</span>
                <div class="line"></div>
            </div>
        </div>
    </div>
</body>
</html>
"""
    return html


class PrintService:
    @staticmethod
    def _load(invoice_id):
        invoice = InvoiceService.get_by_id(invoice_id)
        if not invoice:
            return None, None, "فاکتور پیدا نشد"
        items = InvoiceService.load_items(invoice_id)
        return invoice, items, None

    @staticmethod
    def _write_html(invoice, items, file_path: str) -> None:
        html = build_invoice_html(invoice, items)
        with open(file_path, "w", encoding="utf-8") as f:
            f.write(html)

    @staticmethod
    def print_invoice(invoice_id, parent=None):
        """باز کردن فاکتور در مرورگر برای چاپ (Ctrl+P یا دکمه چاپ)."""
        try:
            invoice, items, err = PrintService._load(invoice_id)
            if err:
                return False, err
            fd, tmp = tempfile.mkstemp(suffix=".html", prefix="pixel_inv_")
            os.close(fd)
            PrintService._write_html(invoice, items, tmp)
            # باز کردن با مرورگر پیش‌فرض
            url = QUrl.fromLocalFile(tmp)
            if not QDesktopServices.openUrl(url):
                webbrowser.open("file://" + tmp.replace("\\", "/"))
            return True, "فاکتور در مرورگر باز شد — برای چاپ دکمه «چاپ / ذخیره PDF» را بزنید"
        except Exception as e:
            logger.exception("Error printing invoice")
            return False, str(e)

    @staticmethod
    def export_invoice_pdf(invoice_id, file_path):
        """خروجی: اگر پسوند html باشد HTML ذخیره می‌شود؛
        اگر pdf باشد ابتدا HTML ساخته و در صورت وجود weasyprint تبدیل می‌شود،
        وگرنه همان HTML کنار مسیر ذخیره می‌شود."""
        try:
            invoice, items, err = PrintService._load(invoice_id)
            if err:
                return False, err

            lower = (file_path or "").lower()
            if lower.endswith(".html") or lower.endswith(".htm"):
                PrintService._write_html(invoice, items, file_path)
                return True, file_path

            # تلاش برای PDF با weasyprint (اختیاری)
            try:
                from weasyprint import HTML  # type: ignore
                html = build_invoice_html(invoice, items)
                # حذف نوار چاپ برای PDF
                html = html.replace('class="print-bar"', 'class="print-bar" style="display:none"')
                base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
                HTML(string=html, base_url=base).write_pdf(file_path)
                return True, file_path
            except Exception as e:
                logger.info("WeasyPrint not available (%s); saving HTML instead", e)
                html_path = file_path.rsplit(".", 1)[0] + ".html"
                PrintService._write_html(invoice, items, html_path)
                # باز کردن برای چاپ دستی به PDF
                QDesktopServices.openUrl(QUrl.fromLocalFile(html_path))
                return True, f"WeasyPrint نصب نیست. فایل HTML ذخیره و باز شد: {html_path}"
        except Exception as e:
            logger.exception("Error exporting invoice")
            return False, str(e)

    # سازگاری با کد قدیمی
    @staticmethod
    def _paint_on_device(device, invoice, items):
        fd, tmp = tempfile.mkstemp(suffix=".html", prefix="pixel_inv_")
        os.close(fd)
        PrintService._write_html(invoice, items, tmp)
        QDesktopServices.openUrl(QUrl.fromLocalFile(tmp))
