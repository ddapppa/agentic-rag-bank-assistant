"""Lokasi file dan pengaturan yang dipakai di seluruh proyek."""

from dataclasses import dataclass
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]

DATA_DIR = ROOT_DIR / "data"
RAW_DIR = DATA_DIR / "raw"
PROCESSED_DIR = DATA_DIR / "processed"
EVAL_DIR = DATA_DIR / "eval"

DOCUMENTS_CSV = DATA_DIR / "documents.csv"        # daftar dokumen yang dipakai (ditulis tangan)
DOWNLOADS_CSV = DATA_DIR / "downloads.csv"        # catatan unduhan (dibuat otomatis)
PAGES_JSONL = PROCESSED_DIR / "pages.jsonl"       # isi PDF, satu baris per halaman
QUESTIONS_CSV = EVAL_DIR / "questions.csv"         # soal uji, jawaban benar, dan halaman sumbernya
EVERYDAY_QUESTIONS_CSV = EVAL_DIR / "questions_everyday.csv"   # soal yang sama dalam bahasa sehari-hari
NEW_QUESTIONS_CSV = EVAL_DIR / "questions_new.csv"     # soal baru, tidak dipakai untuk memilih pengaturan
LAYOUT_EVIDENCE_CSV = EVAL_DIR / "evidence_layout.csv"   # kutipan bukti yang bentuknya berubah di teks layout
ANSWER_REVIEWS_CSV = EVAL_DIR / "answer_reviews.csv"  # koreksi nilai setelah jawabannya dibaca
INDEX_DIR = PROCESSED_DIR / "index"                # indeks pencarian (dibuat scripts/build_index.py)
TABLES_DIR = ROOT_DIR / "reports" / "tables"
FIGURES_DIR = ROOT_DIR / "reports" / "figures"

# Model pengubah teks menjadi vektor (deretan angka yang mewakili makna). Berjalan di CPU.
EMBEDDING_MODEL = "intfloat/multilingual-e5-small"
EMBEDDING_REVISION = "614241f622f53c4eeff9890bdc4f31cfecc418b3"


@dataclass(frozen=True)
class SearchVersion:
    """Pengaturan satu versi pencarian. Ukuran potongan dihitung dalam huruf."""

    name: str
    chunk_size: int
    chunk_overlap: int
    product_name: bool      # nama perusahaan dan produk ditulis di awal tiap potongan
    hybrid: bool            # pencarian makna digabung dengan pencarian kata (BM25)
    top_k: int              # jumlah potongan yang diberikan ke LLM
    join_neighbors: bool = False    # potongan yang bersebelahan disambung lagi sebelum diberikan ke LLM
    index_from: str = ""            # memakai indeks versi lain yang potongannya sama
    layout: bool = False            # teks halaman disusun per sel tabel dan per kolom (src/layout.py)
    whole_documents: bool = False   # dokumen yang produknya disebut di pertanyaan dibaca seluruhnya


VERSIONS = {
    version.name: version
    for version in [
        SearchVersion("baseline", 800, 150, product_name=False, hybrid=False, top_k=5),
        SearchVersion("improved", 400, 80, product_name=True, hybrid=True, top_k=20),
        SearchVersion("joined", 400, 80, product_name=True, hybrid=True, top_k=40, join_neighbors=True, index_from="improved"),
        SearchVersion("layout", 400, 80, product_name=True, hybrid=True, top_k=40, join_neighbors=True, layout=True),
        SearchVersion("full_document", 400, 80, product_name=True, hybrid=True, top_k=40, join_neighbors=True, layout=True,
                      whole_documents=True, index_from="layout"),
    ]
}

# LLM (model penyusun jawaban). Nama model bisa diganti lewat GEMINI_MODEL di file .env.
DEFAULT_GEMINI_MODEL = "gemini-3.5-flash-lite"
LLM_CACHE_DIR = PROCESSED_DIR / "llm_cache"        # jawaban LLM yang sudah pernah diminta

MONITORING_DB = PROCESSED_DIR / "monitoring.sqlite"    # catatan pemakaian aplikasi web
