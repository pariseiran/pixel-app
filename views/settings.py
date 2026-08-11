import os
import shutil

from PyQt6.QtWidgets import QHBoxLayout, QVBoxLayout, QFileDialog
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont, QPixmap
from qfluentwidgets import (
    CardWidget, BodyLabel, TitleLabel, setFont, PushButton, FluentIcon,
    ComboBox, InfoBar, InfoBarPosition, MessageBox, LineEdit, TextEdit,
)

from .base_widget import BaseWidget
from services.settings_service import SettingsService
from services.backup_service import BackupService, BACKUP_DIR
from utils.theme_helper import apply_theme
from utils.events import events

ASSETS_DIR = os.path.join(os.path.dirname(BACKUP_DIR), "assets")


class SettingsWidget(BaseWidget):
    """صفحهٔ تنظیمات سیستم - قبلاً فقط یک آیتم منو بود که با کلیک روی آن
    صرفاً یک پیام InfoBar («تنظیمات سیستم») نشان داده می‌شد و هیچ تنظیمی
    واقعاً وجود نداشت. اکنون شامل انتخاب تم، برندینگ داشبورد (لوگو و نام
    فروشگاه) و پشتیبان‌گیری/بازیابی دیتابیس است.

    نکته: نام فروشگاه/لوگو فقط در کارت بالای داشبورد نمایش داده می‌شود؛
    طبق درخواست، عنوان پنجره و نام «سامانه حسابداری پیکسل» در همه‌جای دیگر
    برنامه ثابت می‌ماند و از این تنظیمات تأثیر نمی‌گیرد.
    """

    def __init__(self, parent=None):
        super().__init__(parent, "تنظیمات سیستم")
        self.setup_ui()

    def setup_ui(self):
        # ====== کارت ظاهر برنامه ======
        appearance_title = TitleLabel("ظاهر برنامه")
        setFont(appearance_title, 13, QFont.Weight.Bold)
        self.content_layout.addWidget(appearance_title)

        appearance_card = self.add_card(min_height=90)
        appearance_layout = QHBoxLayout()
        appearance_layout.setAlignment(Qt.AlignmentFlag.AlignRight)

        theme_label = BodyLabel("تم برنامه:")
        setFont(theme_label, 11)
        appearance_layout.addWidget(theme_label)

        self.theme_combo = ComboBox()
        self.theme_combo.addItem("تیره", userData="dark")
        self.theme_combo.addItem("روشن", userData="light")
        current_theme = SettingsService.get("theme", "dark")
        self.theme_combo.setCurrentIndex(0 if current_theme == "dark" else 1)
        self.theme_combo.currentIndexChanged.connect(self.change_theme)
        appearance_layout.addWidget(self.theme_combo)
        appearance_layout.addStretch()

        appearance_card.layout().addLayout(appearance_layout)

        # ====== کارت برندینگ داشبورد (لوگو و نام فروشگاه) ======
        branding_title = TitleLabel("اطلاعات فروشگاه و فاکتور")
        setFont(branding_title, 13, QFont.Weight.Bold)
        self.content_layout.addWidget(branding_title)

        branding_card = self.add_card(min_height=280)
        branding_layout = QVBoxLayout()

        branding_desc = BodyLabel(
            "نام، لوگو، تلفن و آدرس روی فاکتور چاپ می‌شود. "
            "متن «توضیحات فاکتور» در کادر توجه پایین فاکتور نمایش داده می‌شود."
        )
        branding_desc.setWordWrap(True)
        setFont(branding_desc, 10)
        branding_layout.addWidget(branding_desc)

        def _row(label_text, widget):
            row = QHBoxLayout()
            row.setAlignment(Qt.AlignmentFlag.AlignRight)
            lab = BodyLabel(label_text)
            setFont(lab, 11)
            row.addWidget(lab)
            row.addWidget(widget)
            branding_layout.addLayout(row)

        self.store_name_input = LineEdit()
        self.store_name_input.setFixedWidth(320)
        self.store_name_input.setText(SettingsService.get("store_name", ""))
        self.store_name_input.setPlaceholderText("مثلاً: فروشگاه لوازم یدکی رضایی")
        _row("نام فروشگاه:", self.store_name_input)

        self.store_phone_input = LineEdit()
        self.store_phone_input.setFixedWidth(320)
        self.store_phone_input.setText(SettingsService.get("store_phone", ""))
        self.store_phone_input.setPlaceholderText("مثلاً: 021-12345678")
        _row("تلفن فروشگاه:", self.store_phone_input)

        self.store_address_input = LineEdit()
        self.store_address_input.setFixedWidth(320)
        self.store_address_input.setText(SettingsService.get("store_address", ""))
        self.store_address_input.setPlaceholderText("آدرس کامل فروشگاه")
        _row("آدرس فروشگاه:", self.store_address_input)

        logo_row = QHBoxLayout()
        logo_row.setAlignment(Qt.AlignmentFlag.AlignRight)
        logo_lab = BodyLabel("لوگو:")
        setFont(logo_lab, 11)
        logo_row.addWidget(logo_lab)
        self.logo_preview = BodyLabel()
        logo_path = SettingsService.get("store_logo_path", "")
        self.logo_preview.setText(os.path.basename(logo_path) if logo_path else "لوگویی انتخاب نشده")
        logo_row.addWidget(self.logo_preview)
        btn_choose_logo = PushButton("🖼️ انتخاب لوگو")
        btn_choose_logo.clicked.connect(self.choose_logo)
        logo_row.addWidget(btn_choose_logo)
        branding_layout.addLayout(logo_row)

        notes_lab = BodyLabel("توضیحات فاکتور (کادر توجه):")
        setFont(notes_lab, 11)
        branding_layout.addWidget(notes_lab)
        self.invoice_notes_input = TextEdit()
        self.invoice_notes_input.setFixedHeight(80)
        self.invoice_notes_input.setPlaceholderText(
            "مثلاً:\nاقلام فاکتور را به دقت بررسی کنید.\nدر صورت مغایرت به فروشنده اطلاع دهید."
        )
        default_notes = SettingsService.get(
            "invoice_notes",
            "اقلام فاکتور را به دقت بررسی کنید.\nدر صورت مغایرت به فروشنده اطلاع دهید.",
        )
        self.invoice_notes_input.setPlainText(default_notes.replace("\\n", "\n") if "\\n" in default_notes else default_notes)
        branding_layout.addWidget(self.invoice_notes_input)

        btn_save_branding = PushButton("💾 ذخیره اطلاعات فروشگاه")
        btn_save_branding.clicked.connect(self.save_store_name)
        branding_layout.addWidget(btn_save_branding)

        branding_card.layout().addLayout(branding_layout)

        # ====== کارت پشتیبان‌گیری ======
        backup_title = TitleLabel("پشتیبان‌گیری و بازیابی اطلاعات")
        setFont(backup_title, 13, QFont.Weight.Bold)
        self.content_layout.addWidget(backup_title)

        backup_card = self.add_card(min_height=140)
        backup_layout = QVBoxLayout()

        backup_desc = BodyLabel(
            "با پشتیبان‌گیری، یک نسخهٔ کامل از دیتابیس (اشخاص، کالاها، فاکتورها و ...) "
            "در پوشهٔ database/backups ذخیره می‌شود."
        )
        backup_desc.setWordWrap(True)
        setFont(backup_desc, 10)
        backup_layout.addWidget(backup_desc)

        buttons_layout = QHBoxLayout()
        buttons_layout.setAlignment(Qt.AlignmentFlag.AlignRight)

        btn_backup = PushButton("💾 تهیهٔ نسخهٔ پشتیبان")
        btn_backup.clicked.connect(self.create_backup)
        buttons_layout.addWidget(btn_backup)

        btn_restore = PushButton("🔄 بازیابی از فایل پشتیبان")
        btn_restore.clicked.connect(self.restore_backup)
        buttons_layout.addWidget(btn_restore)

        backup_layout.addLayout(buttons_layout)

        self.last_backups_label = BodyLabel("")
        setFont(self.last_backups_label, 9)
        self.last_backups_label.setStyleSheet("color: #888888;")
        backup_layout.addWidget(self.last_backups_label)


        # دکمه ذخیره پشتیبان در مسیر دلخواه
        btn_backup_as = PushButton("📁 ذخیره پشتیبان در مسیر دیگر…")
        btn_backup_as.clicked.connect(self.create_backup_as)
        buttons_layout.addWidget(btn_backup_as)

        backup_card.layout().addLayout(backup_layout)
        self.refresh_backup_list()

        # ====== خروجی اکسل ======
        excel_title = TitleLabel("خروجی اکسل (گزارش مرتب فارسی)")
        setFont(excel_title, 13, QFont.Weight.Bold)
        self.content_layout.addWidget(excel_title)

        excel_card = self.add_card(min_height=100)
        excel_layout = QVBoxLayout()
        excel_desc = BodyLabel(
            "یک فایل Excel چندبرگه‌ای می‌سازد: خلاصه، کالاها، اشخاص، فاکتورها، "
            "بدهکاران، حساب‌ها و چک‌ها — راست‌چین و با فونت مناسب فارسی."
        )
        excel_desc.setWordWrap(True)
        setFont(excel_desc, 10)
        excel_layout.addWidget(excel_desc)

        excel_btns = QHBoxLayout()
        excel_btns.setAlignment(Qt.AlignmentFlag.AlignRight)
        btn_excel = PushButton("📊 خروجی اکسل کامل")
        btn_excel.clicked.connect(self.export_excel)
        excel_btns.addWidget(btn_excel)
        excel_layout.addLayout(excel_btns)
        excel_card.layout().addLayout(excel_layout)


    def choose_logo(self):
        file_path, _ = QFileDialog.getOpenFileName(
            self, "انتخاب لوگوی فروشگاه", "", "تصاویر (*.png *.jpg *.jpeg *.bmp)"
        )
        if not file_path:
            return
        try:
            os.makedirs(ASSETS_DIR, exist_ok=True)
            ext = os.path.splitext(file_path)[1]
            dest_path = os.path.join(ASSETS_DIR, f"store_logo{ext}")
            shutil.copy2(file_path, dest_path)
            SettingsService.set("store_logo_path", dest_path)
            self.logo_preview.setText(os.path.basename(dest_path))
            events.settings_changed.emit()
            self.show_message("لوگو با موفقیت ذخیره شد.")
        except Exception as e:
            self.show_error(f"خطا در ذخیرهٔ لوگو: {str(e)}")

    def save_store_name(self):
        SettingsService.set("store_name", self.store_name_input.text().strip())
        SettingsService.set("store_phone", self.store_phone_input.text().strip())
        SettingsService.set("store_address", self.store_address_input.text().strip())
        SettingsService.set("invoice_notes", self.invoice_notes_input.toPlainText().strip())
        events.settings_changed.emit()
        self.show_message("اطلاعات فروشگاه و فاکتور ذخیره شد.")

    def change_theme(self):
        # از ایندکس مستقیم استفاده می‌کنیم (نه currentData) تا هیچ ابهامی
        # در تشخیص گزینه‌ی انتخاب‌شده نباشد: ایندکس ۰ = تیره، ایندکس ۱ = روشن
        theme_value = "dark" if self.theme_combo.currentIndex() == 0 else "light"
        apply_theme(theme_value)
        events.settings_changed.emit()
        self.show_message("تم به حالت تیره تغییر کرد" if theme_value == "dark" else "تم به حالت روشن تغییر کرد")

    def create_backup(self):
        success, result = BackupService.create_backup()
        if success:
            self.show_message(f"نسخهٔ پشتیبان ذخیره شد: {os.path.basename(result)}")
            self.refresh_backup_list()
        else:
            self.show_error(f"خطا در پشتیبان‌گیری: {result}")

    def restore_backup(self):
        start_dir = BACKUP_DIR if os.path.isdir(BACKUP_DIR) else ""
        file_path, _ = QFileDialog.getOpenFileName(
            self, "انتخاب فایل پشتیبان", start_dir, "SQLite Database (*.db)"
        )
        if not file_path:
            return

        confirm = MessageBox(
            "تأیید بازیابی",
            "با بازیابی، اطلاعات فعلی با فایل انتخاب‌شده جایگزین می‌شود "
            "(یک نسخهٔ پشتیبان امن از وضعیت فعلی هم گرفته می‌شود). ادامه می‌دهید؟",
            self,
        )
        if not confirm.exec():
            return

        success, message = BackupService.restore_backup(file_path)
        if success:
            self.show_message(message)
            self.refresh_backup_list()
        else:
            self.show_error(f"خطا در بازیابی: {message}")

    def refresh_backup_list(self):
        backups = BackupService.list_backups()
        if backups:
            self.last_backups_label.setText(f"آخرین نسخهٔ پشتیبان: {backups[0]} (تعداد کل: {len(backups)})")
        else:
            self.last_backups_label.setText("هنوز هیچ نسخهٔ پشتیبانی تهیه نشده است.")


    def create_backup_as(self):
        from datetime import datetime
        default_name = f"pixel_backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.db"
        path, _ = QFileDialog.getSaveFileName(
            self, "ذخیره نسخه پشتیبان", default_name, "SQLite Database (*.db)"
        )
        if not path:
            return
        if not path.lower().endswith(".db"):
            path += ".db"
        success, result = BackupService.create_backup_to(path)
        if success:
            self.show_message(f"پشتیبان ذخیره شد:\n{result}")
            self.refresh_backup_list()
        else:
            self.show_error(f"خطا در پشتیبان‌گیری: {result}")

    def export_excel(self):
        from datetime import datetime
        from services.excel_export_service import ExcelExportService
        default_name = f"pixel_export_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
        path, _ = QFileDialog.getSaveFileName(
            self, "ذخیره خروجی اکسل", default_name, "Excel (*.xlsx)"
        )
        if not path:
            return
        if not path.lower().endswith(".xlsx"):
            path += ".xlsx"
        ok, result = ExcelExportService.export_all(path)
        if ok:
            self.show_message(f"فایل اکسل ذخیره شد:\n{result}")
        else:
            self.show_error(result)

    def show_message(self, text):
        InfoBar.success(
            title="موفق",
            content=text,
            orient=Qt.Orientation.Horizontal,
            isClosable=True,
            position=InfoBarPosition.TOP_RIGHT,
            duration=2500,
            parent=self,
        )

    def show_error(self, text):
        InfoBar.error(
            title="خطا",
            content=text,
            orient=Qt.Orientation.Horizontal,
            isClosable=True,
            position=InfoBarPosition.TOP_RIGHT,
            duration=3000,
            parent=self,
        )
