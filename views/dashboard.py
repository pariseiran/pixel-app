# views/dashboard.py
import os

from PyQt6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont, QPixmap
from qfluentwidgets import (
    InfoBar,
    InfoBarPosition,
    CardWidget,
    BodyLabel,
    TitleLabel,
    CaptionLabel,
    StrongBodyLabel,
    setFont,
)

from widgets.cards import create_info_card
from services.finance_service import FinanceService
from services.backup_service import BackupService
from services.settings_service import SettingsService
from views.calendar_widget import JalaliCalendarWidget
from utils.events import events


class DashboardWidget(QWidget):
    """ویجت داشبورد اصلی.

    نسخهٔ قبلی این صفحه کاملاً «یتیم» بود: کارت‌های خلاصه همیشه صفر
    نمایش می‌دادند و لیست تراکنش‌ها یک آرایهٔ ثابت و ساختگی بود. اکنون
    از FinanceService داده‌ی واقعی می‌گیرد، یک کارت لوگو/نام فروشگاه
    (قابل تنظیم از صفحهٔ تنظیمات) در بالای صفحه دارد و یک تقویم فارسی
    ۳۰ روزه با نشانه‌گذاری سررسید چک‌ها نمایش می‌دهد.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("dashboardWidget")
        self.setup_ui()
        # رفرش خودکار: حتی وقتی داشبورد در پس‌زمینه است (تب دیگری باز است)،
        # با هر تغییر در فاکتور/حساب/چک دوباره داده‌ها را می‌خواند
        events.invoice_changed.connect(self.load_data)
        events.account_changed.connect(self.load_data)
        events.cheque_changed.connect(self.load_data)
        events.settings_changed.connect(self.refresh_branding)

    def setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(20)
        layout.setContentsMargins(20, 20, 20, 20)
        self.main_layout = layout

        # ========== کارت لوگو/نام فروشگاه ==========
        self.brand_card = CardWidget(self)
        self.brand_card.setFixedHeight(90)
        brand_layout = QHBoxLayout(self.brand_card)
        brand_layout.setContentsMargins(20, 10, 20, 10)

        self.logo_label = QLabel()
        self.logo_label.setFixedSize(60, 60)
        self.logo_label.setScaledContents(True)
        brand_layout.addWidget(self.logo_label)

        brand_text_layout = QVBoxLayout()
        self.store_name_label = TitleLabel("فروشگاه شما")
        setFont(self.store_name_label, 15, QFont.Weight.Bold)
        brand_text_layout.addWidget(self.store_name_label)

        caption = CaptionLabel("نام و لوگوی فروشگاه از «تنظیمات سیستم» قابل تغییر است")
        self.brand_caption = caption
        brand_text_layout.addWidget(caption)
        brand_layout.addLayout(brand_text_layout)
        brand_layout.addStretch()

        layout.addWidget(self.brand_card)
        self.refresh_branding()

        # ========== کارت‌های خلاصه ==========
        self.cards_layout = QHBoxLayout()
        self.cards_layout.setSpacing(20)
        layout.addLayout(self.cards_layout)

        # ========== محتوای دو ستونه: تراکنش‌ها + تقویم ==========
        columns_layout = QHBoxLayout()
        columns_layout.setSpacing(20)

        # ---- ستون راست: آخرین تراکنش‌ها ----
        right_col = QVBoxLayout()
        title = TitleLabel("آخرین فاکتورها")
        setFont(title, 14, QFont.Weight.Bold)
        right_col.addWidget(title)

        self.transaction_card = CardWidget(self)
        self.transaction_card.setMinimumHeight(280)
        self.transactions_layout = QVBoxLayout(self.transaction_card)
        self.transactions_layout.setSpacing(10)
        right_col.addWidget(self.transaction_card)
        columns_layout.addLayout(right_col, 1)

        # ---- ستون چپ: تقویم ۳۰ روزه ----
        left_col = QVBoxLayout()
        self.calendar_widget = JalaliCalendarWidget()
        left_col.addWidget(self.calendar_widget)
        left_col.addStretch()
        columns_layout.addLayout(left_col, 1)

        layout.addLayout(columns_layout)
        layout.addStretch()

        self.load_data()

    def showEvent(self, event):
        """هر بار که کاربر به این صفحه برمی‌گردد (مثلاً بعد از تغییر لوگو/نام
        فروشگاه یا تم در تنظیمات)، بدون نیاز به بستن و باز کردن دوبارهٔ
        برنامه، داده‌ها و برندینگ را تازه می‌کند."""
        super().showEvent(event)
        self.load_data()

    def refresh_branding(self):
        store_name = SettingsService.get("store_name", "") or "فروشگاه شما"
        self.store_name_label.setText(store_name)

        logo_path = SettingsService.get("store_logo_path", "")
        has_logo = bool(logo_path and os.path.exists(logo_path))
        if has_logo:
            pixmap = QPixmap(logo_path)
            if not pixmap.isNull():
                self.logo_label.setPixmap(pixmap)
                self.logo_label.setVisible(True)
            else:
                has_logo = False
                self.logo_label.setVisible(False)
        else:
            self.logo_label.setVisible(False)

        # وقتی کاربر واقعاً نام/لوگو را تنظیم کرده، دیگر راهنمای «از تنظیمات
        # قابل تغییر است» را نشان نمی‌دهیم (فقط برای حالت پیش‌فرض/راهنما است)
        is_configured = bool(SettingsService.get("store_name", "")) or has_logo
        self.brand_caption.setVisible(not is_configured)

    def load_data(self):
        """بارگذاری/به‌روزرسانی ارقام واقعی داشبورد."""
        self.refresh_branding()

        while self.cards_layout.count():
            item = self.cards_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        total_sales = FinanceService.get_total_sales()
        total_purchases = FinanceService.get_total_purchases()
        profit = FinanceService.get_gross_profit()
        receivables = FinanceService.get_receivables()
        payables = FinanceService.get_payables()
        cash = FinanceService.get_total_account_balance()

        self.cards_layout.addWidget(create_info_card("فروش نهایی", f"{total_sales:,} تومان".replace(",", "٬"), "📈", "#4CAF50"))
        self.cards_layout.addWidget(create_info_card("خرید نهایی", f"{total_purchases:,} تومان".replace(",", "٬"), "📉", "#f44336"))
        self.cards_layout.addWidget(create_info_card("سود ناخالص", f"{profit:,} تومان".replace(",", "٬"), "💼", "#2196F3"))
        self.cards_layout.addWidget(create_info_card("مطالبات", f"{receivables:,} تومان".replace(",", "٬"), "💰", "#FF9800"))
        self.cards_layout.addWidget(create_info_card("بدهی‌ها", f"{payables:,} تومان".replace(",", "٬"), "📤", "#9C27B0"))
        self.cards_layout.addWidget(create_info_card("موجودی حساب‌ها", f"{cash:,} تومان".replace(",", "٬"), "🏦", "#00BCD4"))

        while self.transactions_layout.count():
            item = self.transactions_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        transactions = FinanceService.get_recent_transactions(limit=6)
        if not transactions:
            empty_label = BodyLabel("هنوز هیچ فاکتوری ثبت نشده است. از منوی «فروش و انبار» یا «خرید» شروع کنید.")
            setFont(empty_label, 10)
            self.transactions_layout.addWidget(empty_label)
        else:
            for tx in transactions:
                item_layout = QHBoxLayout()
                item_layout.setContentsMargins(10, 5, 10, 5)

                is_purchase = tx["type"] == "purchase"
                sign = "-" if is_purchase else "+"
                color = "#f44336" if is_purchase else "#4CAF50"
                type_text = "خرید" if is_purchase else "فروش"

                title_label = BodyLabel(f"{type_text} از/به {tx['person_name']}")
                setFont(title_label, 10)
                item_layout.addWidget(title_label)

                item_layout.addStretch()

                amount_label = StrongBodyLabel(f"{sign}{tx['amount']:,} تومان".replace(",", "٬"))
                setFont(amount_label, 10)
                amount_label.setStyleSheet(f"color: {color};")
                item_layout.addWidget(amount_label)

                date_label = CaptionLabel(tx["date"])
                setFont(date_label, 9)
                item_layout.addWidget(date_label)

                self.transactions_layout.addLayout(item_layout)

        self.calendar_widget.load_data()

        # هشدار بکاپ قدیمی
        try:
            files = BackupService.list_backups()
            if not files:
                hint = "⚠️ هنوز نسخه پشتیبان گرفته نشده — از تنظیمات پشتیبان بگیرید."
            else:
                import os, time
                from services.backup_service import BACKUP_DIR
                path = os.path.join(BACKUP_DIR, files[0])
                age_h = (time.time() - os.path.getmtime(path)) / 3600
                if age_h > 24:
                    hint = f"⚠️ آخرین پشتیبان حدود {int(age_h)} ساعت پیش — بهتر است دوباره بگیرید."
                else:
                    hint = f"آخرین پشتیبان: {files[0]}"
            if hasattr(self, 'backup_hint') and self.backup_hint is not None:
                self.backup_hint.setText(hint)
            else:
                self.backup_hint = BodyLabel(hint)
                setFont(self.backup_hint, 10)
                # داشبورد از main_layout استفاده می‌کند نه content_layout
                layout = getattr(self, 'main_layout', None) or self.layout()
                if layout is not None:
                    layout.addWidget(self.backup_hint)
        except Exception:
            pass


    def show_message(self, text):
        """نمایش پیام سراسری - در صورت وجود، از MainWindow استفاده می‌شود
        تا این کد تکراری نباشد."""
        try:
            main_win = self.window()
            if hasattr(main_win, "show_message"):
                main_win.show_message(text)
                return
        except Exception:
            pass

        InfoBar.success(
            title="اطلاعات سیستم",
            content=f"بخش {text} به زودی فعال می‌شود!",
            orient=Qt.Orientation.Horizontal,
            isClosable=True,
            position=InfoBarPosition.TOP_RIGHT,
            duration=2500,
            parent=self
        )
