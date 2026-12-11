import re


E164_PATTERN = re.compile(r"^\+[1-9]\d{7,14}$")
INDIA_MOBILE_PATTERN = re.compile(r"^\+91[6-9]\d{9}$")


def normalize_phone_number(value: str) -> str:
    """Normalize common phone formatting and accept ten-digit Indian mobiles."""
    compact = re.sub(r"[\s().-]", "", value.strip())

    if compact.isdigit():
        if re.fullmatch(r"[6-9]\d{9}", compact):
            compact = f"+91{compact}"
        elif re.fullmatch(r"91[6-9]\d{9}", compact):
            compact = f"+{compact}"
        else:
            raise ValueError("Enter a valid phone number in international format.")

    if not E164_PATTERN.fullmatch(compact):
        raise ValueError("Enter a valid phone number in international format.")

    if compact.startswith("+91") and not INDIA_MOBILE_PATTERN.fullmatch(compact):
        raise ValueError("Enter a valid 10-digit Indian mobile number.")

    return compact
