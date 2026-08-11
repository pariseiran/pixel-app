# views/base_widget.py
from PyQt6.QtWidgets import QWidget, QVBoxLayout
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont
from qfluentwidgets import CardWidget, TitleLabel, setFont


class BaseWidget(QWidget):
    """کلاس پایه برای تمام ویجت‌ها با راست‌چین

    فراهم‌کننده یک لایهٔ اصلی و متد کمکی `add_card` برای افزودن کارت‌های
    محتوایی در ویجت‌های ساده مانند مالی، گزارشات و خریدها.
    """

    def __init__(self, parent=None, title=None):
        super().__init__(parent)
        # راست‌چین کردن خودکار
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.title = title or ""

        # ensure every widget has an object name required by NavigationInterface
        self.setObjectName(self.__class__.__name__)

        # root layout for derived widgets to add content into
        self._root_layout = QVBoxLayout(self)
        self._root_layout.setContentsMargins(12, 12, 12, 12)
        self._root_layout.setSpacing(12)

        # optional title label
        if self.title:
            title_lbl = TitleLabel(self.title)
            setFont(title_lbl, 14, QFont.Weight.Bold)
            self._root_layout.addWidget(title_lbl)

        # provide a standard content layout for derived widgets
        self.content_layout = QVBoxLayout()
        self.content_layout.setSpacing(8)
        self._root_layout.addLayout(self.content_layout)

    def get_title(self):
        return self.title

    def add_card(self, min_height: int = 180) -> CardWidget:
        """Create a CardWidget, add it to the content layout and return it.

        Derived widgets expect this helper to place a card container right
        where they call it (e.g. title → add_card() → title → add_card()),
        so it must append to `content_layout` (in insertion order) rather
        than to `_root_layout` (which would group all cards together at the
        bottom, after every title added via content_layout).
        """
        card = CardWidget(self)
        card.setMinimumHeight(min_height)

        # ensure the card has a layout so callers can call card.layout()
        from PyQt6.QtWidgets import QVBoxLayout
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(12, 12, 12, 12)
        card_layout.setSpacing(8)

        self.content_layout.addWidget(card)
        return card