"""Membaca soal uji (data/eval/questions.csv) dan mencari kutipan buktinya di halaman PDF."""

import re

import pandas as pd

from src import config
from src.documents import X_TOLERANCE_RATIO, visible_part

# Tanda pemisah beberapa kutipan di dalam kolom "bukti".
QUOTE_SEPARATOR = " | "


def load_questions(everyday: bool = False, new: bool = False, layout: bool = False) -> pd.DataFrame:
    """Membaca soal. Kolom kosong menjadi teks kosong, bukan NaN.

    everyday mengganti teks pertanyaannya dengan versi bahasa sehari-hari. Kunci dan buktinya tetap sama.
    new membaca 60 soal lain (N01-N60) yang dikunci sebelum pencarian versi "joined" diukur.
    layout menyesuaikan kutipan bukti dengan teks yang disusun per sel tabel dan per kolom. Faktanya sama, tetapi
    kutipan lama kadang tercampur kata dari kolom sebelahnya.
    """
    if everyday and new:
        raise ValueError("Soal baru sudah ditulis dalam bahasa sehari-hari, jadi tidak punya versi everyday")
    path = config.NEW_QUESTIONS_CSV if new else config.QUESTIONS_CSV
    questions = pd.read_csv(path, dtype=str).fillna("")
    if questions["id"].duplicated().any():
        raise ValueError(f"Ada nomor soal yang kembar di {path.name}")
    if everyday:
        wording = pd.read_csv(config.EVERYDAY_QUESTIONS_CSV, dtype=str).set_index("id")["pertanyaan"]
        questions["pertanyaan"] = [wording[question_id] for question_id in questions["id"]]
    if layout:
        evidence = pd.read_csv(config.LAYOUT_EVIDENCE_CSV, dtype=str).set_index("id")["bukti"]
        questions["bukti"] = [evidence.get(row.id, row.bukti) for row in questions.itertuples()]
    return questions


def parse_sources(sumber: str) -> list[tuple[str, int]]:
    """Mengubah "bca-tahapan:1; shinhan-kpr:2" menjadi [("bca-tahapan", 1), ("shinhan-kpr", 2)]."""
    sources = []
    for item in filter(None, sumber.split("; ")):
        doc_id, page = item.rsplit(":", 1)
        sources.append((doc_id, int(page)))
    return sources


def parse_quotes(bukti: str) -> list[str]:
    return [quote for quote in bukti.split(QUOTE_SEPARATOR) if quote]


def quote_pattern(quote: str) -> str:
    """Kutipan boleh terpotong baris di PDF, jadi spasinya dicocokkan dengan spasi apa pun."""
    return r"\s+".join(re.escape(word) for word in quote.split())


def quote_boxes(page, quote: str) -> list[tuple[float, float, float, float]]:
    """Letak kutipan di halaman, satu kotak per baris (x0, atas, x1, bawah). Kosong kalau tidak ada."""
    matches = visible_part(page).search(quote_pattern(quote), regex=True, x_tolerance_ratio=X_TOLERANCE_RATIO)
    if not matches:
        return []
    lines: dict[int, list[dict]] = {}
    for char in matches[0]["chars"]:
        lines.setdefault(round(char["top"]), []).append(char)
    return [
        (min(c["x0"] for c in chars) - 1, min(c["top"] for c in chars) - 1,
         max(c["x1"] for c in chars) + 1, max(c["bottom"] for c in chars) + 1)
        for chars in lines.values()
    ]
