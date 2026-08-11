def format_price(amount):
    if amount is None or amount == "":
        return "۰"
    try:
        number = int(str(amount).replace(",", "").replace("٬", "").strip())
        return f"{number:,}".replace(",", "٬")
    except (ValueError, TypeError):
        return str(amount)


def attach_live_price_formatting(line_edit):
    """
    اتصال یک QLineEdit به فرمت خودکار «سه‌رقم سه‌رقم» هنگام تایپ (مثلاً
    موجودی اولیه‌ی حساب، مبلغ چک، تخفیف، مبلغ پرداخت‌شده و ...). قبلاً
    این فرمت‌بندی فقط برای قیمت خرید/فروش کالا پیاده‌سازی شده بود و باقی
    فیلدهای مبلغی این قابلیت را نداشتند.

    استفاده: attach_live_price_formatting(self.balance_input)
    """
    state = {"updating": False}

    def _on_changed(_text=None):
        if state["updating"]:
            return
        state["updating"] = True
        try:
            raw_text = line_edit.text()
            digits = "".join(ch for ch in raw_text if ch.isdigit())
            cursor_pos = line_edit.cursorPosition()
            chars_before_cursor_old = len(raw_text[:cursor_pos])
            digits_before_cursor = sum(1 for ch in raw_text[:cursor_pos] if ch.isdigit())

            new_text = format_price(int(digits)) if digits else ""
            line_edit.setText(new_text)

            # تلاش برای نگه‌داشتن مکان‌نما نزدیک همان رقمی که کاربر تایپ می‌کرد
            if digits:
                seen_digits = 0
                new_pos = len(new_text)
                for i, ch in enumerate(new_text):
                    if ch.isdigit():
                        seen_digits += 1
                    if seen_digits == digits_before_cursor:
                        new_pos = i + 1
                        break
                line_edit.setCursorPosition(new_pos)
        finally:
            state["updating"] = False

    line_edit.textChanged.connect(_on_changed)


def to_number(text):
    if not text:
        return 0
    try:
        return int(str(text).replace(",", "").replace("٬", "").strip())
    except ValueError:
        return 0