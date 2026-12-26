"""Cara bacaan LLM disusun dari hasil pencarian, diuji dengan pencarian tiruan."""

import pytest

from src import retrieval
from src.chunks import Chunk, join_chunks, split_text
from src.retrieval import JoiningRetriever, ProductNames, SearchResult, WholeDocumentRetriever

PAGES = {1: "\n".join(f"Baris tabel nomor {number} di halaman satu" for number in range(30)),
         2: "\n".join(f"Baris lain nomor {number} di halaman dua" for number in range(30))}
CHUNKS = [Chunk(f"bank-a:{page}:{number}", "bank-a", page, piece, "Bank A")
          for page, text in PAGES.items() for number, piece in enumerate(split_text(text, 200, 80))]


class FakeRetriever:
    """Mengembalikan potongan yang sudah ditentukan, dari yang terbaik."""

    def __init__(self, *chunk_ids):
        by_id = {chunk.chunk_id: chunk for chunk in CHUNKS}
        self.results = [SearchResult(by_id[chunk_id], 1 / rank) for rank, chunk_id in enumerate(chunk_ids, 1)]

    def search(self, question, k, doc_ids=None):
        return self.results[:k]


def joined(*chunk_ids):
    results = JoiningRetriever(FakeRetriever(*chunk_ids), CHUNKS).search("apa saja", 40)
    return [result.chunk.chunk_id for result in results]


def test_joining_every_chunk_gives_the_page_back():
    for page, text in PAGES.items():
        assert join_chunks([chunk for chunk in CHUNKS if chunk.halaman == page]).teks == text


def test_neighbors_are_joined_and_a_gap_of_one_is_filled():
    assert joined("bank-a:1:3", "bank-a:1:1", "bank-a:1:6") == ["bank-a:1:1-3", "bank-a:1:6"]


def test_pages_are_never_mixed():
    last_of_page_one = [chunk.chunk_id for chunk in CHUNKS if chunk.halaman == 1][-1]
    assert joined("bank-a:2:0", last_of_page_one) == ["bank-a:2:0", last_of_page_one]


TITLES = {"bca-kartu": "BCA Kartu Kredit BCA", "bca-tahapan": "BCA Tahapan BCA", "shinhan-kpr": "Bank Shinhan KPR Shinhan",
          "msig-mobil": "MSIG Asuransi Kendaraan", "msig-cyber": "MSIG Asuransi Cyber", "zurich-motor": "Zurich Asuransi Motor"}
PRODUCTS = {"bca-kartu": "Kartu Kredit BCA", "bca-tahapan": "Tahapan BCA", "shinhan-kpr": "KPR Shinhan",
            "msig-mobil": "Asuransi Kendaraan", "msig-cyber": "Asuransi Cyber", "zurich-motor": "Asuransi Motor"}
LIBRARY = [
    Chunk(f"{doc_id}:{page}:{number}", doc_id, page, f"Bank kredit asuransi, halaman {page} bagian {number} dari {doc_id}", title)
    for doc_id, title in TITLES.items() for page in (1, 2) for number in (0, 1)
]


class PlainSearch:
    """Mencatat dokumen mana yang boleh dicari, lalu mengembalikan satu potongan tetap."""

    def search(self, question, k, doc_ids=None):
        self.allowed = doc_ids
        return [SearchResult(LIBRARY[0], 0.5)]


def test_documents_are_recognised_by_the_product_named_in_the_question():
    names = ProductNames(LIBRARY, PRODUCTS)
    assert names.find("Berapa iuran kartu kredit BCA?") == ["bca-kartu"]
    assert names.find("Bandingkan Tahapan BCA dengan KPR Shinhan") == ["bca-tahapan", "shinhan-kpr"]
    assert names.find("Apa bedanya produk MSIG?") == ["msig-mobil", "msig-cyber"]


def test_words_found_in_most_documents_do_not_name_a_product():
    assert ProductNames(LIBRARY, PRODUCTS).find("Apakah kredit dan asuransi dari bank ini aman?") == []


@pytest.mark.parametrize("question, expected", [
    ("Berapa biaya Tabungan Raya dari Bank Raya?", ["raya"]),
    ("Berapa setoran Tabungan Kerjasama Bank Raya?", ["kerjasama"]),
    ("Apa beda Tabungan Raya dan Tabungan Kerjasama di Bank Raya?", ["raya", "kerjasama"]),
    ("Berapa biaya tabungan di Bank Raya?", ["raya", "kerjasama"]),
    ("Apa yang dijamin asuransi kendaraan MSIG?", ["msig"]),
    ("Bandingkan asuransi kendaraan MSIG dan BCA Insurance", ["msig", "bca"]),
])
def test_a_product_written_in_full_wins_from_products_with_a_similar_name(question, expected):
    products = {"raya": "Tabungan Raya", "kerjasama": "Tabungan Kerjasama", "msig": "Asuransi Kendaraan", "bca": "Asuransi Kendaraan"}
    companies = {"raya": "Bank Raya", "kerjasama": "Bank Raya", "msig": "MSIG", "bca": "BCA Insurance"}
    chunks = [Chunk(f"{doc_id}:1:0", doc_id, 1, "isi", f"{companies[doc_id]} {product}") for doc_id, product in products.items()]
    assert ProductNames(chunks, products).find(question) == expected


def test_named_document_is_read_in_full():
    results = WholeDocumentRetriever(PlainSearch(), LIBRARY, PRODUCTS).search("Berapa plafon KPR Shinhan?", 40)
    assert [(r.chunk.doc_id, r.chunk.halaman) for r in results] == [("shinhan-kpr", 1), ("shinhan-kpr", 2)]
    for result in results:
        assert "bagian 0" in result.chunk.teks and "bagian 1" in result.chunk.teks


def test_plain_search_is_used_when_no_product_is_named_or_the_documents_are_too_long(monkeypatch):
    plain = PlainSearch()
    retriever = WholeDocumentRetriever(plain, LIBRARY, PRODUCTS)
    assert retriever.search("Apakah simpanan saya dijamin?", 40)[0].chunk is LIBRARY[0]
    assert plain.allowed is None
    monkeypatch.setattr(retrieval, "MAX_READING", 10)
    assert retriever.search("Berapa plafon KPR Shinhan?", 40)[0].chunk is LIBRARY[0]
    assert plain.allowed == {"shinhan-kpr"}
