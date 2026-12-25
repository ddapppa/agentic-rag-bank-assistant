"""Menilai jawaban secara otomatis dengan membandingkan angka dan kata kunci.

Penilaian ini sengaja tidak memakai LLM, supaya hasilnya selalu sama kalau diulang. Kelemahannya:
angka yang tertukar antarproduk pada soal perbandingan tidak terdeteksi, jadi jawaban tetap perlu dibaca.
"""

import re

from src.numeric import numbers_in

# Jawaban yang mengaku sebagian informasinya tidak ada, padahal semua soal berkunci punya jawaban lengkap.
INCOMPLETE = re.compile(r"\btidak (ditemukan|disebut\w*|menyebut\w*|tercantum|dicantumkan|mencantumkan)\b")


def matches_key(answer: str, kunci: str) -> bool:
    """Kunci "1%;100000" berarti keduanya harus ada. "0|gratis" berarti salah satu cukup."""
    numbers, words = numbers_in(answer), " ".join(answer.lower().split())
    if INCOMPLETE.search(words):
        return False

    def has(option: str) -> bool:
        if re.fullmatch(r"[\d.]+%?", option):
            return option in numbers
        return re.search(rf"\b{re.escape(option)}\b", words) is not None

    return all(any(has(option) for option in item.split("|")) for item in kunci.split(";"))
