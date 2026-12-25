"""Penyambungan potongan yang bersebelahan, diuji dengan pencarian tiruan."""

from src.chunks import Chunk, join_chunks, split_text
from src.retrieval import JoiningRetriever, SearchResult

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
