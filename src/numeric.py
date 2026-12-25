"""Membaca angka dari teks Indonesia, misalnya "Rp3 juta", "17.000", atau "1,75%"."""

import re

UNITS = {"ribu": 10**3, "rb": 10**3, "juta": 10**6, "jt": 10**6, "miliar": 10**9, "milyar": 10**9}
NUMBER = re.compile(r"(\d(?:[\d.,]*\d)?)\s*(ribu|rb|juta|jt|miliar|milyar|%|persen)?(?![a-z0-9])", re.IGNORECASE)

CITATION_MARK = re.compile(r"\[\d+(?:\s*,\s*\d+)*\]")         # penanda sumber seperti [3] atau [3, 5]
LIST_MARK = re.compile(r"^\s*\d+[.)]\s+", re.MULTILINE)       # nomor urut di awal baris


def parse_number(text: str) -> float:
    """"17.000" dan "17,000" menjadi 17000; "7,99" dan "1.75" menjadi pecahan; "7.500.000,00" menjadi 7500000."""
    if re.fullmatch(r"\d{1,3}([.,]\d{3})(\1|[.,]\d{3})*", text):
        return float(re.sub(r"[.,]", "", text))
    whole, separator, fraction = re.match(r"(.*?)(?:([.,])(\d+))?$", text).groups()
    whole = re.sub(r"[.,]", "", whole)
    return float(f"{whole}.{fraction}") if separator else float(whole)


def numbers_in(text: str) -> set[str]:
    """Semua angka dalam bentuk baku: "Rp3 juta" menjadi "3000000", "1,75%" menjadi "1.75%"."""
    found = set()
    text = CITATION_MARK.sub(" ", text)
    for digits, unit in NUMBER.findall(text):
        unit = unit.lower()
        value = parse_number(digits) * UNITS.get(unit, 1)
        found.add(f"{value:.10g}" + ("%" if unit in ("%", "persen") else ""))
    return found


def unsupported_numbers(answer: str, sources: list[str]) -> set[str]:
    """Angka di jawaban yang tidak ada di pertanyaan maupun kutipan. Tanda jawaban yang dikarang."""
    supported = set().union(*(numbers_in(text) for text in sources))
    plain = {number.rstrip("%") for number in supported}
    return {number for number in numbers_in(LIST_MARK.sub("", answer)) if number.rstrip("%") not in plain}
