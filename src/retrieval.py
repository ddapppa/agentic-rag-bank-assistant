"""Pencarian potongan dokumen: berdasarkan makna (vektor + FAISS), kata (BM25), atau gabungan keduanya."""

import json
import re
import threading
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass
from functools import cache
from itertools import groupby
from pathlib import Path
from typing import Protocol

import faiss
import numpy as np
from rank_bm25 import BM25Okapi
from sentence_transformers import SentenceTransformer

from src import config
from src.chunks import Chunk, build_chunks, join_chunks
from src.documents import load_documents, load_pages

RRF_CONSTANT = 60       # nilai baku untuk penggabungan peringkat
COMMON_IN = 4           # kata yang ada di lebih dari sekian dokumen terlalu umum untuk mengenali produk
MAX_READING = 75_000    # batas panjang dokumen yang dibaca utuh, dalam huruf (kira-kira 20 ribu token)


@dataclass(frozen=True)
class SearchResult:
    chunk: Chunk
    skor: float


class Retriever(Protocol):
    def search(self, question: str, k: int, doc_ids: set[str] | None = None) -> list[SearchResult]:
        """Mengambil k potongan terbaik. Kalau doc_ids diisi, hanya dari dokumen itu."""
        ...


class Embedder:
    """Mengubah teks menjadi vektor. Model E5 meminta awalan berbeda untuk pertanyaan dan isi dokumen."""

    def __init__(self, model_name: str = config.EMBEDDING_MODEL, revision: str | None = config.EMBEDDING_REVISION):
        self.model = SentenceTransformer(model_name, revision=revision, device="cpu")
        self._lock = threading.Lock()       # pemotong katanya tidak boleh dipakai dua permintaan sekaligus

    def encode_passages(self, texts: list[str]) -> np.ndarray:
        return self._encode([f"passage: {text}" for text in texts])

    def encode_query(self, question: str) -> np.ndarray:
        return self._encode([f"query: {question}"])

    def _encode(self, texts: list[str]) -> np.ndarray:
        # Vektor dinormalkan supaya hasil kali titik sama dengan kemiripan kosinus.
        with self._lock:
            return self.model.encode(texts, batch_size=32, normalize_embeddings=True, show_progress_bar=False)


class MissingIndexError(RuntimeError):
    pass


class DenseIndex:
    """Indeks potongan dokumen. Pencariannya menyeluruh (tanpa pendekatan), cukup cepat untuk ribuan potongan."""

    def __init__(self, chunks: list[Chunk], vectors: np.ndarray):
        if len(chunks) != len(vectors):
            raise ValueError("Jumlah potongan dan vektor harus sama")
        self.chunks = chunks
        self.vectors = vectors.astype("float32")
        self.index = faiss.IndexFlatIP(self.vectors.shape[1])
        self.index.add(self.vectors)

    def search(self, query_vector: np.ndarray, k: int) -> list[tuple[int, float]]:
        """Mengembalikan pasangan (posisi potongan, skor), dari yang paling mirip."""
        scores, positions = self.index.search(query_vector.astype("float32"), min(k, len(self.chunks)))
        return [(int(position), float(score)) for score, position in zip(scores[0], positions[0])]

    def save(self, folder: Path) -> None:
        folder.mkdir(parents=True, exist_ok=True)
        np.save(folder / "vectors.npy", self.vectors)
        with open(folder / "chunks.jsonl", "w", encoding="utf-8") as file:
            for chunk in self.chunks:
                file.write(json.dumps(asdict(chunk), ensure_ascii=False) + "\n")

    @classmethod
    def load(cls, folder: Path) -> "DenseIndex":
        with open(folder / "chunks.jsonl", encoding="utf-8") as file:
            chunks = [Chunk(**json.loads(line)) for line in file]
        return cls(chunks, np.load(folder / "vectors.npy"))


class DenseRetriever:
    """Pencarian makna: ambil potongan yang vektornya paling mirip dengan pertanyaan."""

    def __init__(self, embedder: Embedder, index: DenseIndex):
        self.embedder = embedder
        self.index = index

    def search(self, question: str, k: int, doc_ids: set[str] | None = None) -> list[SearchResult]:
        candidates = len(self.index.chunks) if doc_ids else k
        ranking = self.index.search(self.embedder.encode_query(question), candidates)
        return take_best(self.index.chunks, ranking, k, doc_ids)


class HybridRetriever:
    """Gabungan pencarian makna dan kata.

    Kedua cara memberi skor yang satuannya berbeda, jadi yang digabung peringkatnya (Reciprocal Rank Fusion):
    potongan yang peringkatnya tinggi di kedua daftar naik ke atas.
    """

    def __init__(self, embedder: Embedder, index: DenseIndex):
        self.embedder = embedder
        self.index = index
        self.keyword_index = BM25Okapi([tokenize(chunk.teks_cari) for chunk in index.chunks])

    def search(self, question: str, k: int, doc_ids: set[str] | None = None) -> list[SearchResult]:
        meaning = self.index.search(self.embedder.encode_query(question), len(self.index.chunks))
        meaning_order = [position for position, _ in meaning]
        keyword_order = np.argsort(-self.keyword_index.get_scores(tokenize(question)), kind="stable")
        scores = fuse_rankings([meaning_order, keyword_order], len(self.index.chunks))
        ranking = [(int(position), float(scores[position])) for position in np.argsort(-scores, kind="stable")]
        return take_best(self.index.chunks, ranking, k, doc_ids)


class JoiningRetriever:
    """Menyambung lagi potongan hasil pencarian yang bersebelahan.

    Potongan kecil mudah dicari, tetapi baris tabel bisa terpisah dari judul kolomnya. Setelah disambung, LLM membaca
    bagian yang utuh dan tidak membaca baris yang sama dua kali.
    """

    def __init__(self, retriever: Retriever, chunks: list[Chunk]):
        self.retriever = retriever
        self.chunks = chunks
        self.positions = {chunk.chunk_id: position for position, chunk in enumerate(chunks)}

    def search(self, question: str, k: int, doc_ids: set[str] | None = None) -> list[SearchResult]:
        """k adalah jumlah potongan yang dicari. Setelah disambung, jumlah bacaannya lebih sedikit."""
        scores = {self.positions[result.chunk.chunk_id]: result.skor for result in self.retriever.search(question, k, doc_ids)}
        passages = [SearchResult(join_chunks([self.chunks[position] for position in run]),
                                 max(scores[position] for position in run if position in scores))
                    for run in neighbor_runs(self.chunks, list(scores))]
        return sorted(passages, key=lambda passage: -passage.skor)


class ProductNames:
    """Mengenali dokumen yang nama perusahaan atau produknya disebut di pertanyaan, tanpa LLM.

    products berisi nama produk tiap dokumen, tanpa nama perusahaannya.
    """

    def __init__(self, chunks: list[Chunk], products: dict[str, str]):
        self.titles = {chunk.doc_id: set(tokenize(chunk.judul)) for chunk in chunks}
        self.products = {doc_id: tokenize(product) for doc_id, product in products.items()}
        vocabulary = defaultdict(set)
        for chunk in chunks:
            vocabulary[chunk.doc_id].update(tokenize(chunk.teks_cari))
        documents_with = Counter(word for words in vocabulary.values() for word in words)
        self.distinctive = {word for title in self.titles.values() for word in title
                            if len(word) > 2 and documents_with[word] <= COMMON_IN}

    def find(self, question: str) -> list[str]:
        """Dokumen yang paling cocok dengan nama di pertanyaan.

        "Kartu Kredit BCA" cocok dengan semua dokumen BCA, tetapi yang dipilih hanya dokumen kartu kreditnya, karena kata
        yang cocok di dokumen BCA lain hanya sebagian dari itu.

        Produk yang namanya tertulis lengkap didahulukan. Tanpa aturan ini, "Tabungan Raya dari Bank Raya" cocok dengan
        dua tabungan milik Bank Raya, dan angkanya bisa diambil dari produk yang salah.
        """
        words = tokenize(question)
        matches = {doc_id: title & set(words) for doc_id, title in self.titles.items() if title & set(words) & self.distinctive}
        written = {doc_id for doc_id in matches if contains(words, self.products[doc_id])}

        def beaten(doc_id: str, other: str) -> bool:
            if doc_id in written and self.products[doc_id] != self.products[other]:
                return False
            tie = matches[doc_id] == matches[other]
            return matches[doc_id] < matches[other] or (tie and other in written and doc_id not in written)

        return [doc_id for doc_id in matches if not any(beaten(doc_id, other) for other in matches)]


class WholeDocumentRetriever:
    """Memberikan seluruh isi dokumen yang produknya disebut di pertanyaan, satu kutipan per halaman.

    Dokumennya pendek (2 sampai 13 halaman), jadi tidak perlu ditebak bagian mana yang memuat jawabannya. Kalau tidak ada
    produk yang disebut, atau dokumennya terlalu banyak untuk dibaca semua, dipakai pencarian biasa.
    """

    def __init__(self, retriever: Retriever, chunks: list[Chunk], products: dict[str, str]):
        self.retriever = retriever
        self.names = ProductNames(chunks, products)
        self.pages = defaultdict(list)
        for (doc_id, _), page in groupby(chunks, key=lambda chunk: (chunk.doc_id, chunk.halaman)):
            self.pages[doc_id].append(join_chunks(list(page)))

    def search(self, question: str, k: int, doc_ids: set[str] | None = None) -> list[SearchResult]:
        """k hanya dipakai kalau yang berjalan pencarian biasa."""
        named = [doc_id for doc_id in self.names.find(question) if doc_ids is None or doc_id in doc_ids]
        pages = [page for doc_id in named for page in self.pages[doc_id]]
        if pages and sum(len(page.teks) for page in pages) <= MAX_READING:
            return [SearchResult(page, 1.0) for page in pages]
        return self.retriever.search(question, k, set(named) or doc_ids)


def neighbor_runs(chunks: list[Chunk], positions: list[int]) -> list[list[int]]:
    """Mengelompokkan posisi yang bersebelahan di halaman yang sama. Celah satu potongan ikut diisi."""
    runs: list[list[int]] = []
    for position in sorted(positions):
        previous = runs[-1][-1] if runs else None
        if (previous is not None and position - previous <= 2
                and (chunks[previous].doc_id, chunks[previous].halaman) == (chunks[position].doc_id, chunks[position].halaman)):
            runs[-1].extend(range(previous + 1, position + 1))
        else:
            runs.append([position])
    return runs


def take_best(chunks: list[Chunk], ranking: list[tuple[int, float]], k: int, doc_ids: set[str] | None) -> list[SearchResult]:
    """Mengambil k hasil teratas dari pasangan (posisi, skor) yang sudah berurutan."""
    results = [SearchResult(chunks[position], score) for position, score in ranking
               if doc_ids is None or chunks[position].doc_id in doc_ids]
    return results[:k]


def tokenize(text: str) -> list[str]:
    return re.findall(r"\w+", text.lower())


def contains(words: list[str], phrase: list[str]) -> bool:
    """Apakah kata-kata phrase muncul berurutan di dalam words."""
    return any(words[start:start + len(phrase)] == phrase for start in range(len(words)))


def fuse_rankings(orders: list, size: int) -> np.ndarray:
    """Skor gabungan tiap potongan dari beberapa urutan. Setiap urutan memuat semua posisi, terbaik lebih dulu."""
    scores = np.zeros(size)
    for order in orders:
        scores[np.asarray(order)] += 1 / (RRF_CONSTANT + np.arange(size))
    return scores


def index_folder(version: config.SearchVersion) -> Path:
    return config.INDEX_DIR / (version.index_from or version.name)


def document_titles() -> dict[str, str]:
    return {row.doc_id: f"{row.perusahaan} {row.produk}" for row in load_documents().itertuples()}


def product_names() -> dict[str, str]:
    """Nama produk tanpa keterangan dalam kurung: "Tabungan Raya (Perseorangan)" menjadi "Tabungan Raya"."""
    return {row.doc_id: re.sub(r"\s*\(.*?\)", "", row.produk) for row in load_documents().itertuples()}


def build_index(version: config.SearchVersion, embedder: Embedder) -> DenseIndex:
    titles = document_titles() if version.product_name else None
    chunks = build_chunks(load_pages(version.layout), version.chunk_size, version.chunk_overlap, titles)
    return DenseIndex(chunks, embedder.encode_passages([chunk.teks_cari for chunk in chunks]))


@cache
def load_embedder() -> Embedder:
    """Model pencarian dimuat sekali saja, juga kalau beberapa versi dipakai bersamaan."""
    return Embedder()


@cache
def load_retriever(version: config.SearchVersion) -> Retriever:
    """Memuat indeks sekali saja, lalu dipakai bersama oleh semua sistem."""
    folder = index_folder(version)
    if not folder.exists():
        raise MissingIndexError(f"Indeks {version.name} belum ada. Jalankan: python scripts/build_index.py --versi {version.name}")
    index = DenseIndex.load(folder)
    retriever = (HybridRetriever if version.hybrid else DenseRetriever)(load_embedder(), index)
    if version.join_neighbors:
        retriever = JoiningRetriever(retriever, index.chunks)
    return WholeDocumentRetriever(retriever, index.chunks, product_names()) if version.whole_documents else retriever
