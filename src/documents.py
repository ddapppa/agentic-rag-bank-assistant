"""Mengunduh PDF RIPLAY dan membaca isinya per halaman.

PDF tidak ikut diunggah ke GitHub karena hak ciptanya milik perusahaan penerbit.
Yang disimpan di repo hanya daftar link, tanggal unduh, dan sidik jari file (SHA-256)
supaya orang lain bisa memastikan mereka memakai versi dokumen yang sama.
"""

import hashlib
import json
import re
from datetime import date
from pathlib import Path

import pandas as pd
import pdfplumber
import requests

from src import config

HEADERS = {"User-Agent": "Mozilla/5.0"}
TIMEOUT_SECONDS = 60

# Jarak antarhuruf (relatif terhadap ukuran huruf) yang dianggap spasi. Nilai bawaan pdfplumber
# membuat sebagian kata menempel, misalnya "KendaraanBermotor".
X_TOLERANCE_RATIO = 0.15


def load_documents() -> pd.DataFrame:
    """Membaca daftar dokumen dan memastikan doc_id tidak ada yang kembar."""
    documents = pd.read_csv(config.DOCUMENTS_CSV)
    duplicated = documents.loc[documents["doc_id"].duplicated(), "doc_id"].tolist()
    if duplicated:
        raise ValueError(f"doc_id kembar di documents.csv: {duplicated}")
    return documents


def pdf_path(doc_id: str) -> Path:
    return config.RAW_DIR / f"{doc_id}.pdf"


def sha256_of(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def download_document(doc_id: str, url: str) -> dict:
    """Mengunduh satu PDF. Kegagalan dicatat, tidak menghentikan unduhan lain."""
    record = {"doc_id": doc_id, "url": url, "tanggal_unduh": date.today().isoformat()}
    try:
        response = requests.get(url, headers=HEADERS, timeout=TIMEOUT_SECONDS)
        response.raise_for_status()
        if not response.content.startswith(b"%PDF"):
            raise ValueError("isi file bukan PDF")
    except (requests.RequestException, ValueError) as error:
        return record | {"status": f"gagal: {error}"}

    path = pdf_path(doc_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(response.content)
    return record | {
        "status": "ok",
        "ukuran_kb": round(len(response.content) / 1024),
        "sha256": sha256_of(path),
    }


def decode_cid(text: str) -> str:
    """Mengembalikan kode "(cid:85)" menjadi huruf.

    Kode ini muncul kalau font di PDF tidak menyertakan tabel hurufnya (contoh: BCA Insurance).
    Pada font tersebut nomor kode = nomor huruf ASCII dikurangi 29, dan 191 adalah gabungan "fi".
    """
    def to_letter(match: re.Match) -> str:
        code = int(match.group(1))
        if code == 191:
            return "fi"
        return chr(code + 29) if 3 <= code <= 97 else match.group(0)

    return re.sub(r"\(cid:(\d+)\)", to_letter, text)


def visible_part(page):
    """Membuang huruf di luar batas halaman.

    Dokumen Astra Life menyimpan isi halaman sebelahnya di luar area yang tampak. Tanpa penyaringan,
    kalimat dari halaman 3 ikut terbaca di halaman 2, sehingga nomor halaman sitasinya salah.
    """
    left, top, right, bottom = page.bbox

    def is_visible(obj: dict) -> bool:
        if obj["object_type"] != "char":
            return True
        center_x, center_y = (obj["x0"] + obj["x1"]) / 2, (obj["top"] + obj["bottom"]) / 2
        return left <= center_x <= right and top <= center_y <= bottom

    return page.filter(is_visible)


def _page_text(page) -> str:
    text = visible_part(page).extract_text(x_tolerance_ratio=X_TOLERANCE_RATIO) or ""
    return decode_cid(text).strip()


def read_pages(doc_id: str) -> list[dict]:
    """Membaca teks satu PDF. Nomor halaman dimulai dari 1, sama seperti di pembaca PDF."""
    with pdfplumber.open(pdf_path(doc_id)) as pdf:
        return [
            {"doc_id": doc_id, "halaman": number, "teks": _page_text(page)}
            for number, page in enumerate(pdf.pages, start=1)
        ]


def save_pages(pages: list[dict]) -> None:
    config.PAGES_JSONL.parent.mkdir(parents=True, exist_ok=True)
    lines = (json.dumps(page, ensure_ascii=False) for page in pages)
    config.PAGES_JSONL.write_text("\n".join(lines) + "\n", encoding="utf-8")


def load_pages() -> pd.DataFrame:
    return pd.read_json(config.PAGES_JSONL, lines=True)
