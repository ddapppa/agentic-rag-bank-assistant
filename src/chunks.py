"""Memotong isi halaman menjadi potongan kecil yang bisa dicari.

Potongan tidak pernah melewati batas halaman, supaya nomor halaman yang disebut selalu tepat.
"""

from dataclasses import dataclass, replace

import pandas as pd


@dataclass(frozen=True)
class Chunk:
    chunk_id: str      # contoh: "bca-tahapan:1:0" (dokumen, halaman, urutan potongan)
    doc_id: str
    halaman: int
    teks: str
    judul: str = ""     # perusahaan dan nama produk; kosong pada versi dasar

    @property
    def teks_cari(self) -> str:
        """Teks yang dipakai untuk mencari. Judul membantu membedakan produk yang isinya mirip."""
        return f"{self.judul}\n{self.teks}" if self.judul else self.teks


def split_text(text: str, size: int, overlap: int) -> list[str]:
    """Memotong teks di batas baris. Baris terakhir diulang di potongan berikutnya (overlap).

    Pengulangan itu menjaga kalimat yang terbelah tetap utuh di salah satu potongan.
    """
    if not 0 <= overlap < size:
        raise ValueError("overlap harus lebih kecil dari ukuran potongan")
    pieces, current = [], []
    for line in _short_lines(text, size):
        if current and _length(current) + len(line) > size:
            pieces.append("\n".join(current))
            current = _tail(current, overlap)
            while current and _length(current) + len(line) > size:
                current.pop(0)
        current.append(line)
    if current:
        pieces.append("\n".join(current))
    return pieces


def build_chunks(pages: pd.DataFrame, size: int, overlap: int, titles: dict[str, str] | None = None) -> list[Chunk]:
    """Memotong semua halaman. `titles` berisi judul per dokumen, untuk versi yang memakai nama produk."""
    titles = titles or {}
    return [
        Chunk(f"{page.doc_id}:{page.halaman}:{number}", page.doc_id, int(page.halaman), piece,
              titles.get(page.doc_id, ""))
        for page in pages.itertuples()
        for number, piece in enumerate(split_text(page.teks, size, overlap))
    ]


def join_chunks(chunks: list[Chunk]) -> Chunk:
    """Menyambung potongan yang berurutan di satu halaman. Baris yang diulang (overlap) hanya ditulis sekali."""
    first, last = chunks[0], chunks[-1]
    if first is last:
        return first
    lines = first.teks.split("\n")
    for chunk in chunks[1:]:
        following = chunk.teks.split("\n")
        repeated = next(size for size in range(min(len(lines), len(following)), -1, -1)
                        if lines[len(lines) - size:] == following[:size])
        lines += following[repeated:]
    return replace(first, chunk_id=f"{first.chunk_id}-{last.chunk_id.rsplit(':', 1)[1]}", teks="\n".join(lines))


def _length(lines: list[str]) -> int:
    """Panjang gabungan baris, termasuk tanda baris baru di antaranya."""
    return sum(len(line) + 1 for line in lines)


def _short_lines(text: str, size: int) -> list[str]:
    """Baris tanpa spasi berlebih. Baris yang lebih panjang dari ukuran potongan dibelah."""
    lines = [" ".join(line.split()) for line in text.splitlines()]
    return [line[start:start + size] for line in lines if line for start in range(0, len(line), size)]


def _tail(lines: list[str], overlap: int) -> list[str]:
    """Baris-baris terakhir yang panjangnya tidak melebihi overlap."""
    tail: list[str] = []
    for line in reversed(lines):
        if _length(tail) + len(line) > overlap:
            break
        tail.insert(0, line)
    return tail
