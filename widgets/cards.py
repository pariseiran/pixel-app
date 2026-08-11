from PyQt6.QtWidgets import QVBoxLayout, QSizePolicy
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont
from qfluentwidgets import CardWidget, BodyLabel, StrongBodyLabel, setFont, Theme


def create_info_card(title, amount, icon, color=None):
    """
    ساخت کارت اطلاعات
    
    Args:
        title (str): عنوان کارت
        amount (str): مبلغ
        icon (str): یونیکد آیکون
        color (str, optional): رنگ مبلغ. اگر None باشد از رنگ پیش‌فرض استفاده می‌شود.
    
    Returns:
        CardWidget: کارت ساخته شده
    """
    card = CardWidget()
    card.setMinimumHeight(130)
    card.setMinimumWidth(180)
    card.setSizePolicy(
        QSizePolicy.Policy.Expanding,
        QSizePolicy.Policy.Fixed
    )
    
    layout = QVBoxLayout(card)
    layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
    layout.setSpacing(8)
    
    # آیکون
    icon_label = BodyLabel(icon)
    setFont(icon_label, 32)
    icon_label.setStyleSheet("color: inherit;")
    layout.addWidget(icon_label, alignment=Qt.AlignmentFlag.AlignCenter)
    
    # عنوان
    title_label = BodyLabel(title)
    setFont(title_label, 12)
    title_label.setStyleSheet("color: inherit;")
    layout.addWidget(title_label, alignment=Qt.AlignmentFlag.AlignCenter)
    
    # مبلغ
    amount_label = StrongBodyLabel(amount)
    setFont(amount_label, 20)
    
    if color:
        amount_label.setStyleSheet(f"color: {color};")
    else:
        amount_label.setStyleSheet("color: inherit;")
    
    layout.addWidget(amount_label, alignment=Qt.AlignmentFlag.AlignCenter)
    
    return card