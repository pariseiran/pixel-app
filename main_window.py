# main_window.py
from PyQt6.QtWidgets import QWidget
from PyQt6.QtCore import Qt
from qfluentwidgets import (
    FluentWindow, 
    NavigationItemPosition,
    InfoBar,
    InfoBarPosition,
    FluentIcon,
    setTheme,
    Theme,
    MessageBox,
)

from views.dashboard import DashboardWidget
from views.persons import PersonsWidget
from views.products import ProductsWidget
from views.sales_warehouse import SalesWarehouseWidget
from views.finance import FinanceWidget
from views.reports import ReportsWidget
from views.users import UsersWidget
from views.purchases import PurchasesWidget
from views.checks import ChecksWidget
from views.audit_log import AuditLogWidget
from views.settings import SettingsWidget
from auth import AuthManager
from services.settings_service import SettingsService
from utils.theme_helper import apply_theme
from services.backup_service import BackupService
import logging


class MainWindow(FluentWindow):
    """پنجره اصلی برنامه با چیدمان راست‌چین و آیکون‌های ویندوز ۱۱"""
    
    def __init__(self):
        super().__init__()
        self.setWindowTitle("📊 سامانه حسابداری شخصی پیکسل")
        self.resize(1120, 700)
        
        # تنظیم تم بر اساس تنظیمات ذخیره‌شده (پیش‌فرض: تیره)
        apply_theme(SettingsService.get("theme", "dark"), persist=False)
        
        # تنظیمات منوی کناری
        self.navigationInterface.setMenuButtonVisible(True)
        self.navigationInterface.setExpandWidth(260)
        
        # ========== صفحه داشبورد ==========
        self.dashboard = DashboardWidget(self)
        self.addSubInterface(
            self.dashboard, 
            FluentIcon.HOME, 
            "داشبورد اصلی"
        )
        
        # ========== صفحات اصلی با آیکون‌های استاندارد ==========
        
        # مدیریت اشخاص
        self.persons_widget = PersonsWidget(self)
        self.addSubInterface(
            self.persons_widget,
            FluentIcon.PEOPLE,
            "مدیریت اشخاص"
        )
        
        # مدیریت کالاها
        self.products_widget = ProductsWidget(self)
        self.addSubInterface(
            self.products_widget,
            FluentIcon.TAG,
            "مدیریت کالاها"
        )
        
        # فروش و انبار (ادغام‌شده - چون فروشگاه انبار جداگانه‌ای ندارد و
        # فاکتور فروش مهم‌ترین بخش است، تب «فاکتورهای فروش» پیش‌فرض است)
        self.sales_warehouse_widget = SalesWarehouseWidget(self)
        self.addSubInterface(
            self.sales_warehouse_widget,
            FluentIcon.SHOPPING_CART,
            "فروش و انبار"
        )
        
        # مدیریت خرید
        self.purchases_widget = PurchasesWidget(self)
        self.addSubInterface(
            self.purchases_widget,
            FluentIcon.MARKET,
            "مدیریت خرید"
        )

        # مدیریت چک‌ها (دریافتی و صادره)
        self.checks_widget = ChecksWidget(self)
        self.addSubInterface(
            self.checks_widget,
            FluentIcon.CALENDAR,
            "مدیریت چک‌ها"
        )
        
        # گزارشات مالی
        self.reports_widget = ReportsWidget(self)
        self.addSubInterface(
            self.reports_widget,
            FluentIcon.PIE_SINGLE,
            "گزارشات مالی"
        )
        
        # مدیریت مالی (شامل تب حساب‌ها)
        self.finance_widget = FinanceWidget(self)
        self.addSubInterface(
            self.finance_widget,
            FluentIcon.DOCUMENT,
            "مدیریت مالی"
        )
        
        # ========== آیتم‌های پایین منو ==========
        
        # گزارش تغییرات کاربران (فقط برای مدیر سیستم)
        if AuthManager.is_admin():
            self.audit_log_widget = AuditLogWidget(self)
            self.addSubInterface(
                self.audit_log_widget,
                FluentIcon.HISTORY,
                "گزارش تغییرات کاربران",
                position=NavigationItemPosition.BOTTOM
            )

        # مدیریت کاربران (فقط برای مدیر سیستم قابل مشاهده است)
        if AuthManager.is_admin():
            self.users_widget = UsersWidget(self)
            self.addSubInterface(
                self.users_widget,
                FluentIcon.PEOPLE,
                "مدیریت کاربران",
                position=NavigationItemPosition.BOTTOM
            )
        
        # تنظیمات (اکنون یک صفحهٔ واقعی با تغییر تم، برندینگ داشبورد و
        # پشتیبان‌گیری/بازیابی است، قبلاً فقط یک پیام نمایشی بود)
        self.settings_widget = SettingsWidget(self)
        self.addSubInterface(
            self.settings_widget,
            FluentIcon.SETTING,
            "تنظیمات سیستم",
            position=NavigationItemPosition.BOTTOM
        )
        
        # درباره ما
        self.navigationInterface.addItem(
            routeKey="about",
            icon=FluentIcon.INFO,
            text="درباره نرم‌افزار",
            onClick=self.show_about,
            position=NavigationItemPosition.BOTTOM
        )
    
    def show_about(self):
        user = AuthManager.get_current_user() or "-"
        role = "مدیر سیستم" if AuthManager.is_admin() else "کاربر"
        MessageBox(
            "درباره نرم‌افزار",
            f"سامانه حسابداری شخصی پیکسل\n"
            f"کاربر جاری: {user} ({role})\n\n"
            f"شامل: اشخاص، کالاها، فروش و انبار، خرید، چک‌ها، مالی، گزارشات، "
            f"مدیریت کاربران، گزارش تغییرات و تنظیمات.",
            self
        ).exec()
    
    def show_message(self, text):
        """نمایش پیام سراسری"""
        InfoBar.success(
            title="عملیات موفق",
            content=f"صفحه {text} با موفقیت بارگذاری شد.",
            orient=Qt.Orientation.Horizontal,
            isClosable=True,
            position=InfoBarPosition.TOP_RIGHT,
            duration=2500,
            parent=self
        )

    def closeEvent(self, event):
        """پشتیبان‌گیری خودکار هنگام بستن برنامه — حیاتی برای مغازه کوچک."""
        try:
            ok, result = BackupService.create_backup()
            if ok:
                logging.getLogger("app").info("Auto backup on exit: %s", result)
            else:
                logging.getLogger("app").warning("Auto backup failed: %s", result)
        except Exception:
            logging.getLogger("app").exception("Auto backup on exit failed")
        super().closeEvent(event)
