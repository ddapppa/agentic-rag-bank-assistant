"""Bentuk jawaban dan format kutipan yang sama untuk semua sistem tanya jawab."""

from dataclasses import dataclass, field

from src.chunks import Chunk


@dataclass(frozen=True)
class Answer:
    jawaban: str
    ditolak: bool
    sumber: list[tuple[str, int]]      # (dokumen, halaman) yang disebut LLM
    konteks: list[Chunk]               # semua potongan yang dilihat LLM
    token_masuk: int
    token_keluar: int
    detik: float                       # waktu cari + waktu LLM
    panggilan_llm: int = 1
    alat: list[str] = field(default_factory=list)            # alat yang dipakai, berurutan (hanya agen)
    perhitungan: list[str] = field(default_factory=list)     # contoh: "0.02 * 30000000 = 600000" (hanya agen)
    kutipan_setelah_cari: list[int] = field(default_factory=list)   # jumlah potongan setelah tiap pencarian (hanya agen)


def format_quote(number: int, chunk: Chunk) -> str:
    return f"[{number}] Dokumen: {chunk.judul or chunk.doc_id}, halaman {chunk.halaman}\n{chunk.teks}"


def cited_pages(numbers: list[int], chunks: list[Chunk]) -> list[tuple[str, int]]:
    """Mengubah nomor kutipan menjadi (dokumen, halaman). Nomor yang tidak ada diabaikan."""
    pages = [(chunks[n - 1].doc_id, chunks[n - 1].halaman) for n in numbers if 1 <= n <= len(chunks)]
    return list(dict.fromkeys(pages))
