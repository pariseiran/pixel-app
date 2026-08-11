import re


def validate_phone(phone):
    if not phone:
        return True
    pattern = r'^09\d{9}$'
    return bool(re.match(pattern, phone))


def validate_email(email):
    if not email:
        return True
    pattern = r'^[\w\.-]+@[\w\.-]+\.\w+$'
    return bool(re.match(pattern, email))


def validate_required(value):
    return bool(value and str(value).strip())


def validate_number(value):
    if not value:
        return True
    try:
        int(value)
        return True
    except ValueError:
        return False