from PyQt6.QtWidgets import QWidget, QVBoxLayout
from PyQt6.QtCore import Qt
from qfluentwidgets import BodyLabel, TitleLabel, setFont, CardWidget


class InvoicesWidget(QWidget):
    """
    صفحهٔ قدیمی «مدیریت فاکتورها» — دیگر در منوی اصلی استفاده نمی‌شود.
    فاکتورهای فروش در «فروش و انبار» و فاکتورهای خرید در «مدیریت خرید»
    مدیریت می‌شوند. این ویجت فقط برای سازگاری نگه داشته شده است.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("invoicesWidget")
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.setup_ui()

    def setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(20)
        layout.setContentsMargins(20, 20, 20, 20)

        title = TitleLabel("مدیریت فاکتورها")
        setFont(title, 18, True)
        layout.addWidget(title)

        content_card = CardWidget(self)
        content_card.setMinimumHeight(200)
        card_layout = QVBoxLayout(content_card)
        card_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        message = BodyLabel(
            "فاکتورهای فروش را از منوی «فروش و انبار»\n"
            "و فاکتورهای خرید را از منوی «مدیریت خرید» مدیریت کنید."
        )
        setFont(message, 12)
        message.setAlignment(Qt.AlignmentFlag.AlignCenter)
        card_layout.addWidget(message)

        layout.addWidget(content_card)
        layout.addStretch()
