from PyQt6.QtWidgets import QVBoxLayout, QHBoxLayout, QFormLayout, QApplication
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QKeySequence, QShortcut
from qfluentwidgets import Dialog, PrimaryPushButton, PushButton, LineEdit, ComboBox, FluentIcon


class BaseDialog(Dialog):
    """کلاس پایه برای همه دیالوگ‌ها"""

    def __init__(self, title, content, parent=None):
        super().__init__(title, content, parent)

        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        # اندازه متناسب با صفحه (لپ‌تاپ ۱۴ اینچ هم جا شود)
        screen = QApplication.primaryScreen()
        if screen:
            g = screen.availableGeometry()
            self.resize(min(520, int(g.width() * 0.45)), min(560, int(g.height() * 0.75)))
        else:
            self.resize(480, 520)
        self.buttonGroup.hide()

        self.main_layout = self.layout()
        if self.main_layout is None:
            self.main_layout = QVBoxLayout(self)

        self.main_layout.setSpacing(15)
        self.main_layout.setContentsMargins(20, 20, 20, 20)
        self._save_callback = None

    def keyPressEvent(self, event):
        """Enter در فیلدها ذخیره را صدا می‌زند (اگر callback ثبت شده باشد)."""
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            if self._save_callback and not event.isAutoRepeat():
                self._save_callback()
                return
        super().keyPressEvent(event)

    def create_form(self):
        form_layout = QFormLayout()
        form_layout.setFormAlignment(Qt.AlignmentFlag.AlignRight)
        form_layout.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        form_layout.setSpacing(10)
        return form_layout

    def create_input(self, placeholder="", text=""):
        input_widget = LineEdit()
        input_widget.setPlaceholderText(placeholder)
        input_widget.setAlignment(Qt.AlignmentFlag.AlignRight)
        if text:
            input_widget.setText(text)
        return input_widget

    def create_combo(self, items):
        combo = ComboBox()
        for text, data in items:
            # در ComboBox مربوط به qFluentWidgets، پارامتر دوم addItem
            # آیکون است، نه userData — باید با userData= پاس داده شود.
            combo.addItem(text, userData=data)
        return combo

    def add_buttons(self, save_callback):
        self._save_callback = save_callback
        btn_layout = QHBoxLayout()
        btn_layout.setAlignment(Qt.AlignmentFlag.AlignRight)

        btn_save = PrimaryPushButton("💾 ذخیره")
        btn_save.clicked.connect(save_callback)
        btn_layout.addWidget(btn_save)

        btn_cancel = PushButton("❌ انصراف")
        btn_cancel.clicked.connect(self.reject)
        btn_layout.addWidget(btn_cancel)

        self.main_layout.addLayout(btn_layout)
        QShortcut(QKeySequence("Ctrl+S"), self, activated=save_callback)
