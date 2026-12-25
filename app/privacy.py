"""Menyamarkan data pribadi sebelum pertanyaan dikirim ke LLM dan sebelum dicatat."""

import re

EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
# Minimal 10 angka berurutan, boleh diselingi spasi atau tanda hubung: NIK, telepon, kartu, dan rekening.
LONG_NUMBER = re.compile(r"\+?\d(?:[ -]?\d){9,}")


def mask_personal_data(text: str) -> str:
    text = EMAIL.sub("[email]", text)
    return LONG_NUMBER.sub(lambda match: match[0] if _is_amount(match[0]) else "[nomor]", text)


def _is_amount(number: str) -> bool:
    """Jumlah uang tanpa titik ribuan, misalnya 1500000000. NIK tidak pernah berakhiran 0000."""
    return number.isdigit() and number.endswith("0000") and not number.startswith("0")
