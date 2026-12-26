"""Ukuran ketepatan pencarian dokumen dan sitasi, dan uji selisih dua versi."""

from math import comb, sqrt

import pandas as pd

from src.chunks import Chunk
from src.questions import parse_quotes, parse_sources


def required_pages(question) -> list[tuple[str, set[int]]]:
    """Halaman yang harus ditemukan: (dokumen, halaman-halaman yang sama-sama membuktikan)."""
    others = parse_sources(question.sumber_lain)
    return [(doc_id, {page} | {p for d, p in others if d == doc_id})
            for doc_id, page in parse_sources(question.sumber)]


def score_retrieval(question, chunks: list[Chunk]) -> dict[str, bool]:
    """Menilai hasil pencarian satu soal. Soal perbandingan baru dianggap lolos kalau SEMUA dokumennya ditemukan."""
    needed = required_pages(question)
    found_docs = {chunk.doc_id for chunk in chunks}
    found_pages = {(chunk.doc_id, chunk.halaman) for chunk in chunks}
    # Kalimat yang sama di dokumen produk lain tidak dihitung sebagai bukti. Garis pemisah sel tabel (|) diabaikan.
    needed_docs = {doc_id for doc_id, _ in needed}
    texts = [" ".join(chunk.teks.replace(" | ", " ").split()).lower() for chunk in chunks if chunk.doc_id in needed_docs]
    return {
        "dokumen_benar": all(doc_id in found_docs for doc_id, _ in needed),
        "halaman_benar": all(any((doc_id, page) in found_pages for page in pages) for doc_id, pages in needed),
        "kutipan_ada": all(any(quote.lower() in text for text in texts) for quote in parse_quotes(question.bukti)),
    }


def citation_correct(question, cited: list[tuple[str, int]]) -> bool:
    """Setiap dokumen yang diperlukan disebut dengan halaman yang benar, dan tidak ada halaman salah yang ikut disebut."""
    needed = required_pages(question)
    allowed = {(doc_id, page) for doc_id, pages in needed for page in pages}
    complete = all(any((doc_id, page) in cited for page in pages) for doc_id, pages in needed)
    return complete and set(cited) <= allowed


def mcnemar(before: pd.Series, after: pd.Series) -> tuple[int, int, float]:
    """Jumlah soal yang membaik, yang memburuk, dan nilai p uji McNemar.

    Nilai p adalah peluang munculnya selisih sebesar itu kalau kedua versi sebenarnya sama baik.
    """
    better, worse = int((after & ~before).sum()), int((before & ~after).sum())
    changed = better + worse
    p_value = min(1, 2 * sum(comb(changed, i) for i in range(min(better, worse) + 1)) / 2**changed)
    return better, worse, p_value


def confidence_interval(correct: int, total: int) -> tuple[float, float]:
    """Rentang 95% (cara Wilson) untuk bagian jawaban yang benar.

    Soal uji hanya contoh dari semua pertanyaan yang mungkin. Dengan soal lain yang sejenis, nilainya kemungkinan besar
    ada di dalam rentang ini.
    """
    z = 1.96
    share, spread = correct / total, z**2 / total
    margin = z * sqrt(share * (1 - share) / total + spread / (4 * total))
    return (share + spread / 2 - margin) / (1 + spread), (share + spread / 2 + margin) / (1 + spread)
