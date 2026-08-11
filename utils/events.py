"""
سیستم رویداد مرکزی برنامه (Central Event Bus).

قبلاً بعد از ذخیره‌شدن داده در یک دیالوگ (مثلاً افزودن شخص)، فقط همان
صفحه‌ای که دیالوگ را باز کرده بود رفرش می‌شد. صفحات دیگری که به همان
داده وابسته بودند (مثلاً داشبورد، گزارشات، مدیریت مالی) هیچ‌وقت خودشان
را به‌روزرسانی نمی‌کردند، مگر با زدن دستی دکمه‌ی «به‌روزرسانی» یا حتی
بستن و باز کردن برنامه.

جریان درست:
    کاربر -> افزودن/ویرایش/حذف در یک Dialog
          -> Service عملیات دیتابیس را انجام می‌دهد
          -> Service سیگنال مربوطه را emit می‌کند
          -> هر صفحه‌ای که به این سیگنال گوش می‌دهد، خودش را رفرش می‌کند

استفاده:
    from utils.events import events
    events.person_changed.emit()          # بعد از موفقیت در سرویس/دیالوگ
    events.person_changed.connect(self.load_data)   # داخل صفحه‌ای که وابسته است
"""

from PyQt6.QtCore import QObject, pyqtSignal


class AppEvents(QObject):
    person_changed = pyqtSignal()
    product_changed = pyqtSignal()
    category_changed = pyqtSignal()
    invoice_changed = pyqtSignal()   # هم فروش هم خرید - چون هر دو روی همان جدول کار می‌کنند
    account_changed = pyqtSignal()
    cheque_changed = pyqtSignal()
    user_changed = pyqtSignal()
    settings_changed = pyqtSignal()  # نام فروشگاه، لوگو، تم و ...


# نمونه‌ی سراسری - تنها یک بار در کل برنامه ساخته می‌شود
events = AppEvents()
