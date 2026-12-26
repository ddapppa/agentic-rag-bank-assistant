"""Menghubungkan halaman web dengan sistem tanya jawab, dan mencatat setiap pemakaian."""

import re
import time

import pandas as pd

from app.monitoring import UsageLog
from app.privacy import mask_personal_data
from app.schemas import Reply, Source
from src import config
from src.answer import Answer, cited_pages
from src.documents import load_documents
from src.llm import GeminiClient
from src.numeric import CITATION_MARK
from src.systems import QuestionAnswerer, load_system

MODES = {"rag": "rag_full_document", "agen": "agent"}      # versi terbaik dari tiap jenis, lihat notebook 03 dan 04
LLM_ATTEMPTS = 2                                           # ada orang yang menunggu, jadi jangan mencoba terlalu lama
COMMON_WORDS = {"Bank", "Indonesia", "Life", "Syariah"}        # tidak cukup untuk mengenali perusahaannya

STEP_NAMES = {
    "cari_dokumen": "cari dokumen",
    "bandingkan_produk": "bandingkan produk",
    "hitung": "hitung",
    "jawab": "jawab",
    "tolak": "tolak",
}


class Assistant:
    def __init__(self, systems: dict[str, QuestionAnswerer], documents: pd.DataFrame, log: UsageLog):
        self.systems = systems
        titles = [display_title(row.perusahaan, row.produk) for row in documents.itertuples()]
        self.documents = documents.assign(judul=titles).set_index("doc_id")
        self.log = log

    def ask(self, question: str, mode: str) -> Reply:
        question = mask_personal_data(question)
        start = time.perf_counter()
        try:
            answer = self.systems[mode].answer(question)
        except Exception as error:
            self.log.record_failure(mode, question, time.perf_counter() - start, error)
            raise
        seconds = time.perf_counter() - start
        self.log.record_answer(mode, question, seconds, answer)
        return Reply(jawaban=renumber_marks(answer), ditolak=answer.ditolak,
                     sumber=[self._source(*page) for page in answer.sumber],
                     langkah=[STEP_NAMES.get(name, name) for name in answer.alat],
                     perhitungan=answer.perhitungan, detik=round(seconds, 1))

    def _source(self, doc_id: str, page: int) -> Source:
        document = self.documents.loc[doc_id]
        return Source(judul=document.judul, halaman=page, url=f"{document.url}#page={page}")


def display_title(company: str, product: str) -> str:
    """Nama perusahaan tidak diulang kalau sudah ada di nama produknya, misalnya "Kartu Kredit BCA"."""
    company_words = set(company.split()) - COMMON_WORDS
    return product if company_words & set(product.split()) else f"{company} {product}"


def renumber_marks(answer: Answer) -> str:
    """Mengganti nomor kutipan yang dilihat LLM, misalnya [16], dengan urutannya di daftar sumber."""
    def replace(match: re.Match) -> str:
        cited = cited_pages([int(number) for number in re.findall(r"\d+", match[0])], answer.konteks)
        positions = sorted(answer.sumber.index(page) + 1 for page in cited if page in answer.sumber)
        return f" [{', '.join(map(str, positions))}]" if positions else ""

    return re.sub(" ?" + CITATION_MARK.pattern, replace, answer.jawaban)


def load_assistant() -> Assistant:
    """Memuat penghubung Gemini, model pencarian, dan indeks. Perlu beberapa detik."""
    llm = GeminiClient(max_attempts=LLM_ATTEMPTS)
    systems = {mode: load_system(name, llm) for mode, name in MODES.items()}
    return Assistant(systems, load_documents(), UsageLog(config.MONITORING_DB))
