from PyQt6.QtWidgets import QTableWidgetItem
from PyQt6.QtCore import Qt
from widgets.crud_page import CrudPage
from database.models import Invoice
from services.invoice_service import InvoiceService
from utils.table_helpers import create_text_item, create_number_item, create_center_item
from utils.helpers import format_price
from views.sales_dialogs import InvoiceDialog
from auth import AuthManager
from utils.events import events
from utils.constants import PAYMENT_LABELS_SHORT
from services.print_service import PrintService
from qfluentwidgets import PushButton, FluentIcon


class SalesWidget(CrudPage):
    """ویجت مدیریت فاکتورهای فروش با استفاده از CrudPage"""

    #: حذف فاکتور فروش فقط برای مدیر سیستم مجاز است
    admin_only_delete = True

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("salesWidget")
        # رفرش خودکار بعد از هر تغییر در فاکتورها (فروش یا خرید، هرجای برنامه)
        events.invoice_changed.connect(self.load_data)

    def setup_extra_toolbar_buttons(self, toolbar_layout):
        self.btn_print = PushButton("🖨️ چاپ")
        self.btn_print.clicked.connect(self.print_selected)
        toolbar_layout.addWidget(self.btn_print)
        self.btn_return = PushButton("↩️ برگشت")
        self.btn_return.clicked.connect(self.return_selected)
        toolbar_layout.addWidget(self.btn_return)
        self.btn_cancel = PushButton("⛔ ابطال")
        self.btn_cancel.setToolTip("ابطال فاکتور نهایی — فقط مدیر (موجودی و تسویه برمی‌گردد)")
        self.btn_cancel.clicked.connect(self.cancel_selected)
        toolbar_layout.addWidget(self.btn_cancel)
    
    def get_service(self):
        return InvoiceService()
    
    def load_data(self):
        """بارگذاری فقط فاکتورهای فروش (type='sale').

        قبلاً این صفحه همهٔ ردیف‌های جدول invoices را می‌خواند؛ از آنجا که
        اکنون فاکتور خرید هم در همین جدول ذخیره می‌شود، بدون این فیلتر
        فاکتورهای خرید هم اشتباهاً در لیست فروش نمایش داده می‌شدند.
        """
        self.table.setRowCount(0)
        try:
            data = InvoiceService.get_all(invoice_type='sale')
            for row, item in enumerate(data):
                self.table.insertRow(row)
                self.create_item(item, row)
            if len(data) == 0:
                self.show_warning("هیچ فاکتور فروشی ثبت نشده است!")
        except Exception as e:
            self.show_error(f"خطا در بارگذاری داده‌ها: {str(e)}")

    def search(self):
        keyword = self.search_input.text().strip()
        if not keyword:
            self.load_data()
            return
        self.table.setRowCount(0)
        try:
            data = InvoiceService.search(keyword, invoice_type='sale')
            for row, item in enumerate(data):
                self.table.insertRow(row)
                self.create_item(item, row)
        except Exception as e:
            self.show_error(f"خطا در جستجو: {str(e)}")
    
    def get_headers(self):
        return ["شماره", "تاریخ", "مشتری", "جمع کل", "مبلغ نهایی", "نوع پرداخت", "مانده", "وضعیت"]
    
    def get_column_widths(self):
        return [88, 78, 140, 110, 110, 88, 105, 72]
    
    def get_title(self):
        return "فروش"
    
    def create_item(self, invoice, row):
        self.table.setItem(row, 0, create_center_item(invoice.code))
        self.table.setItem(row, 1, create_text_item(invoice.date))
        self.table.setItem(row, 2, create_text_item(invoice.customer_name))
        self.table.setItem(row, 3, create_number_item(format_price(invoice.total_amount)))
        self.table.setItem(row, 4, create_number_item(format_price(invoice.final_amount)))

        payment_item = create_center_item(PAYMENT_LABELS_SHORT.get(invoice.payment_type, invoice.payment_type or "-"))
        self.table.setItem(row, 5, payment_item)

        remaining_item = create_number_item(format_price(invoice.remaining_amount))
        if invoice.remaining_amount > 0:
            remaining_item.setForeground(Qt.GlobalColor.red)
        self.table.setItem(row, 6, remaining_item)

        status_map = {'draft': 'پیش‌نویس', 'final': 'نهایی', 'canceled': 'لغو شده'}
        status_text = status_map.get(invoice.status, invoice.status)
        status_item = create_center_item(status_text)
        
        if invoice.status == 'final':
            status_item.setBackground(Qt.GlobalColor.green)
            status_item.setForeground(Qt.GlobalColor.white)
        elif invoice.status == 'canceled':
            status_item.setBackground(Qt.GlobalColor.red)
            status_item.setForeground(Qt.GlobalColor.white)
        
        self.table.setItem(row, 7, status_item)
    
    def get_add_dialog(self):
        return InvoiceDialog(self)
    
    def get_edit_dialog(self, invoice_id):
        invoice = Invoice.get_by_id(invoice_id)
        if invoice and invoice.status == 'draft':
            return InvoiceDialog(self, invoice)
        return None
    
    def get_search_placeholder(self):
        return "جستجوی فاکتور..."
    
    def get_item_id(self, row):
        """دریافت شناسه فاکتور از کد آن"""
        code = self.table.item(row, 0).text()
        invoice = Invoice.get_by_code(code)
        return invoice.id if invoice else None
    
    def delete_selected(self):
        """بازنویسی متد حذف برای مدیریت فاکتورها"""
        if self.admin_only_delete and not AuthManager.is_admin():
            self.show_warning("حذف فاکتور فقط برای مدیر سیستم مجاز است!")
            return

        current_row = self.table.currentRow()
        if current_row == -1:
            self.show_warning("لطفاً یک فاکتور را انتخاب کنید!")
            return
        
        try:
            code = self.table.item(current_row, 0).text()
            invoice = Invoice.get_by_code(code)
            
            if not invoice:
                self.show_warning("فاکتور پیدا نشد!")
                return
            
            if invoice.status == 'final':
                self.show_warning("فاکتور نهایی حذف نمی‌شود.\nاز دکمه «ابطال» (فقط مدیر) استفاده کنید.")
                return
            
            from qfluentwidgets import MessageBox
            msg = MessageBox(
                "تأیید حذف",
                f"آیا از حذف فاکتور '{code}' مطمئن هستید؟",
                self
            )
            
            if msg.exec():
                result = self.get_service().delete(invoice.id, username=AuthManager.get_current_user())
                if isinstance(result, tuple):
                    success, message = result
                    if success:
                        self.load_data()
                        self.show_success(message)
                    else:
                        self.show_warning(message)
                else:
                    if result:
                        self.load_data()
                        self.show_success("فاکتور با موفقیت حذف شد!")
                    else:
                        self.show_warning("امکان حذف این فاکتور وجود ندارد!")
        except Exception as e:
            self.show_error(f"خطا در حذف: {str(e)}")
    
    def edit_selected(self):
        """بازنویسی متد ویرایش برای فاکتورها"""
        current_row = self.table.currentRow()
        if current_row == -1:
            self.show_warning("لطفاً یک فاکتور را انتخاب کنید!")
            return
        
        try:
            code = self.table.item(current_row, 0).text()
            invoice = Invoice.get_by_code(code)
            
            if not invoice:
                self.show_warning("فاکتور پیدا نشد!")
                return
            
            if invoice.status == 'final':
                self.show_warning("فاکتور نهایی قابل ویرایش نیست.\nبرای اصلاح: مدیر باید «ابطال» کند، سپس فاکتور جدید ثبت شود.")
                return
            
            dialog = self.get_edit_dialog(invoice.id)
            if dialog and dialog.exec():
                self.load_data()
                self.show_success("فاکتور با موفقیت ویرایش شد!")
        except Exception as e:
            self.show_error(f"خطا در ویرایش: {str(e)}")

    def print_selected(self):
        row = self.table.currentRow()
        if row == -1:
            self.show_warning("لطفاً یک فاکتور را انتخاب کنید!")
            return
        try:
            # شناسه فاکتور را از سرویس با کد می‌گیریم
            code = self.table.item(row, 0).text()
            inv = InvoiceService.get_by_code(code)
            if not inv:
                self.show_warning("فاکتور پیدا نشد!")
                return
            ok, msg = PrintService.print_invoice(inv.id, parent=self)
            if ok:
                self.show_success("چاپ انجام شد")
            elif msg and "لغو" not in msg:
                self.show_error(msg)
        except Exception as e:
            self.show_error(str(e))

    def return_selected(self):
        row = self.table.currentRow()
        if row == -1:
            self.show_warning("لطفاً یک فاکتور فروش نهایی را انتخاب کنید!")
            return
        try:
            code = self.table.item(row, 0).text()
            inv = InvoiceService.get_by_code(code)
            if not inv:
                self.show_warning("فاکتور پیدا نشد!")
                return
            if inv.status != 'final':
                self.show_warning("فقط فاکتور نهایی قابل برگشت است!")
                return
            from qfluentwidgets import MessageBox
            box = MessageBox(
                "برگشت از فروش",
                f"آیا از برگشت کامل فاکتور {inv.code} مطمئن هستید؟\nموجودی کالاها به انبار برمی‌گردد.",
                self,
            )
            if not box.exec():
                return
            ok, result = InvoiceService.create_sale_return(
                inv.id, username=AuthManager.get_current_user()
            )
            if ok:
                self.show_success(f"برگشت ثبت شد: {getattr(result, 'code', '')}")
                self.load_data()
            else:
                self.show_error(str(result))
        except Exception as e:
            self.show_error(str(e))

    def cancel_selected(self):
        """ابطال فاکتور — فقط مدیر؛ موجودی و تسویه برمی‌گردد، سند در سابقه می‌ماند."""
        if not AuthManager.is_admin():
            self.show_warning("ابطال فاکتور فقط برای مدیر سیستم مجاز است!")
            return
        current_row = self.table.currentRow()
        if current_row == -1:
            self.show_warning("لطفاً یک فاکتور را انتخاب کنید!")
            return
        try:
            code = self.table.item(current_row, 0).text()
            invoice = Invoice.get_by_code(code)
            if not invoice:
                self.show_warning("فاکتور پیدا نشد!")
                return
            if invoice.status == "canceled":
                self.show_warning("این فاکتور قبلاً ابطال شده است.")
                return
            from qfluentwidgets import MessageBox
            msg = MessageBox(
                "تأیید ابطال فاکتور",
                f"فاکتور «{code}» ابطال شود؟\n\n"
                f"• موجودی کالا برمی‌گردد\n"
                f"• اثر تسویه روی حساب خنثی می‌شود\n"
                f"• چک‌های در انتظار مرتبط لغو می‌شوند\n"
                f"• فاکتور حذف نمی‌شود (وضعیت: ابطال‌شده)\n\n"
                f"در صورت نیاز بعداً فاکتور جدید ثبت کنید.",
                self,
            )
            if not msg.exec():
                return
            ok, message = InvoiceService.cancel_invoice(
                invoice.id,
                username=AuthManager.get_current_user(),
                reason="ابطال از فهرست",
            )
            if ok:
                self.load_data()
                self.show_success(message)
            else:
                self.show_warning(message)
        except Exception as e:
            self.show_error(f"خطا در ابطال: {str(e)}")

