import os
import sys

PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from PyQt6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont
from qfluentwidgets import (
    CardWidget,
    TitleLabel,
    BodyLabel,
    setFont,
    PushButton,
    LineEdit,
    FluentIcon,
    InfoBar,
    InfoBarPosition,
    IconWidget,
    setTheme,
    Theme,
)
from auth import AuthManager


class LoginWindow(QWidget):
    """پنجره ورود به سیستم با ظاهر Fluent"""
    
    def __init__(self, on_login_success):
        super().__init__()
        self.on_login_success = on_login_success
        
        self.setWindowTitle("ورود به سیستم — پیکسل")
        self.setMinimumSize(360, 420)
        self.resize(380, 440)
        # پنجره ورود همیشه روی بقیه باشد تا گم نشود
        self.setWindowFlags(
            self.windowFlags()
            | Qt.WindowType.WindowStaysOnTopHint
        )
        
        # ========== راست‌چین ==========
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        
        # پس‌زمینه مات تا روی دسکتاپ دیده شود (transparent گاهی باعث «ناپدید» شدن می‌شد)
        self.setStyleSheet(
            "LoginWindow { background-color: #202020; }"
        )
        
        # ========== Layout اصلی ==========
        main_layout = QVBoxLayout(self)
        main_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        main_layout.setSpacing(10)
        main_layout.setContentsMargins(15, 15, 15, 15)
        
        # ========== کارت لاگین ==========
        card = CardWidget()
        card.setFixedWidth(250)
        
        card_layout = QVBoxLayout(card)
        card_layout.setSpacing(8)
        card_layout.setContentsMargins(20, 20, 20, 20)
        
        # ========== لوگو / آیکون ==========
        logo_layout = QHBoxLayout()
        logo_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        
        icon_widget = IconWidget(FluentIcon.PEOPLE, self)
        icon_widget.setFixedSize(32, 32)
        logo_layout.addWidget(icon_widget)
        
        card_layout.addLayout(logo_layout)
        
        # ========== عنوان ==========
        title = TitleLabel("ورود")
        setFont(title, 16, QFont.Weight.Bold)
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        card_layout.addWidget(title)
        
        card_layout.addSpacing(5)
        
        # ========== نام کاربری ==========
        username_label = BodyLabel("نام کاربری")
        setFont(username_label, 9)
        card_layout.addWidget(username_label)
        
        self.username_input = LineEdit()
        self.username_input.setPlaceholderText("نام کاربری")
        self.username_input.setFixedHeight(28)
        self.username_input.returnPressed.connect(self.handle_login)
        card_layout.addWidget(self.username_input)
        
        # ========== رمز عبور ==========
        password_label = BodyLabel("رمز عبور")
        setFont(password_label, 9)
        card_layout.addWidget(password_label)
        
        self.password_input = LineEdit()
        self.password_input.setPlaceholderText("رمز عبور")
        self.password_input.setEchoMode(LineEdit.EchoMode.Password)
        self.password_input.setFixedHeight(28)
        self.password_input.returnPressed.connect(self.handle_login)
        card_layout.addWidget(self.password_input)
        
        card_layout.addSpacing(3)
        
        # ========== دکمه ورود ==========
        self.login_btn = PushButton("ورود")
        self.login_btn.setIcon(FluentIcon.ACCEPT)
        self.login_btn.setFixedHeight(32)
        self.login_btn.clicked.connect(self.handle_login)
        card_layout.addWidget(self.login_btn)
        
        # ========== نسخه ==========
        version = BodyLabel("v1.0")
        setFont(version, 7)
        version.setAlignment(Qt.AlignmentFlag.AlignCenter)
        version.setStyleSheet("color: #555555;")
        card_layout.addWidget(version)
        
        main_layout.addWidget(card)
    
    def handle_login(self):
        """مدیریت ورود کاربر"""
        username = self.username_input.text().strip()
        password = self.password_input.text().strip()
        
        if not username or not password:
            InfoBar.warning(
                title="خطا",
                content="لطفاً نام کاربری و رمز عبور را وارد کنید!",
                orient=Qt.Orientation.Horizontal,
                isClosable=True,
                position=InfoBarPosition.TOP,
                duration=3000,
                parent=self
            )
            return
        
        if AuthManager.login(username, password):
            self.on_login_success()
        else:
            InfoBar.error(
                title="خطا",
                content="نام کاربری یا رمز عبور اشتباه است!",
                orient=Qt.Orientation.Horizontal,
                isClosable=True,
                position=InfoBarPosition.TOP,
                duration=3000,
                parent=self
            )
            self.password_input.clear()
            self.password_input.setFocus()