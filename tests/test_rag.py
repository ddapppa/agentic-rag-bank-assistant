"""RAG satu langkah, diuji dengan pencarian dan LLM tiruan."""

import json

import pytest

from src.chunks import Chunk
from src.llm import LLMResponse
from src.rag import SimpleRAG
from src.retrieval import SearchResult

CHUNKS = [Chunk(f"bank-a:{page}:0", "bank-a", page, f"Biaya di halaman {page}", "Bank A") for page in (1, 2, 3)]


class FakeRetriever:
    def search(self, question, k, doc_ids=None):
        return [SearchResult(chunk, 1.0) for chunk in CHUNKS[:k]]


class FakeLLM:
    name = "tiruan"

    def __init__(self, **output):
        self.output = output

    def generate(self, system, prompt, schema):
        self.prompt = prompt
        return LLMResponse(json.dumps(self.output), token_masuk=10, token_keluar=5, detik=0.5)


def test_answers_with_the_cited_page():
    llm = FakeLLM(ditolak=False, jawaban="Biayanya ada", sumber=[2, 9])        # kutipan nomor 9 tidak ada
    answer = SimpleRAG(FakeRetriever(), llm, k=2).answer("Berapa biayanya?")
    assert answer.sumber == [("bank-a", 2)]
    assert "Biaya di halaman 2" in llm.prompt
    assert "Biaya di halaman 3" not in llm.prompt


@pytest.mark.refusal
def test_a_refusal_never_shows_a_source():
    llm = FakeLLM(ditolak=True, jawaban="Maaf, tidak ada di dokumen.", sumber=[1])
    answer = SimpleRAG(FakeRetriever(), llm, k=2).answer("Berapa kurs dolar?")
    assert answer.ditolak
    assert answer.sumber == []
