PERSON_TYPES = {
    "customer": "مشتری",
    "supplier": "تامین‌کننده",
    "both": "هر دو",
}

PAYMENT_TYPES = {
    "cash": "نقدی (صندوق)",
    "pos": "کارتخوان (POS)",
    "card_to_card": "کارت به کارت",
    "paya": "پایا / پل / ساتنا",
    "transfer": "انتقال بانکی (سایر)",
    "card": "کارت",
    "cheque": "چک",
    "credit": "نسیه (بدون پرداخت)",
}

IMMEDIATE_PAYMENT_TYPES = frozenset(
    {"cash", "pos", "card_to_card", "paya", "transfer", "card"}
)

PAYMENT_LABELS_SHORT = {
    "cash": "نقد",
    "pos": "POS",
    "card_to_card": "کارت‌به‌کارت",
    "paya": "پایا",
    "transfer": "انتقال",
    "card": "کارت",
    "cheque": "چک",
    "credit": "نسیه",
}
