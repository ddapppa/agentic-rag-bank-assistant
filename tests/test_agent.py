"""Pengaman agen, diuji dengan LLM tiruan supaya tidak memakai kuota Gemini."""

import json

import pandas as pd
import pytest

from src.agent import CHUNKS_PER_COMPARED_PRODUCT, MAX_STEPS, UNSURE_MESSAGE, Agent
from src.chunks import Chunk
from src.llm import ToolCall, ToolResponse
from src.retrieval import SearchResult

PRODUCTS = pd.DataFrame([
    {"doc_id": "bank-a", "perusahaan": "Bank A", "produk": "Tabungan", "kategori": "tabungan"},
    {"doc_id": "bank-b", "perusahaan": "Bank B", "produk": "Tabungan", "kategori": "tabungan"},
])


class FakeRetriever:
    def __init__(self):
        self.requests = []

    def search(self, question, k, doc_ids=None):
        self.requests.append((k, doc_ids))
        doc_id = min(doc_ids) if doc_ids else "bank-a"
        return [SearchResult(Chunk(f"{doc_id}:1:{i}", doc_id, 1, f"Biaya ke-{i} sebesar Rp{i}5.000", doc_id), 1.0)
                for i in range(1, 4)]


class ScriptedLLM:
    """Memanggil alat sesuai naskah. Setelah naskahnya habis, langkah terakhir diulang."""

    name = "tiruan"

    def __init__(self, *steps):
        self.steps = steps
        self.received = []

    def call_tools(self, system, messages, tools, allowed=None):
        self.received.append((json.loads(json.dumps(messages)), allowed))
        calls = self.steps[min(len(self.received), len(self.steps)) - 1]
        return ToolResponse([ToolCall(name, arguments, str(i)) for i, (name, arguments) in enumerate(calls)],
                            isi_model="{}", token_masuk=10, token_keluar=5, detik=0.5)

    def last_result(self):
        return self.received[-1][0][-1]["hasil"][-1]["hasil"]


SEARCH = [("cari_dokumen", {"pertanyaan": "biaya", "produk": "bank-a"})]


def reply(text, sources=(1,)):
    return [("jawab", {"jawaban": text, "sumber": list(sources)})]


def refuse(reason):
    return [("tolak", {"sebab": reason, "pesan": "Maaf, tidak bisa."})]


def run(*steps):
    llm = ScriptedLLM(*steps)
    return Agent(FakeRetriever(), llm, PRODUCTS).answer("Berapa biayanya untuk 4 orang?"), llm


def test_answers_with_the_cited_page():
    answer, _ = run(SEARCH, reply("Rp15.000"))
    assert not answer.ditolak
    assert answer.sumber == [("bank-a", 1)]
    assert answer.alat == ["cari_dokumen", "jawab"]


@pytest.mark.refusal
def test_sends_back_numbers_that_are_not_in_the_quotes():
    answer, llm = run(SEARCH, reply("Rp99.000"), reply("Rp25.000"))
    assert "99000" in llm.last_result()
    assert answer.jawaban == "Rp25.000"


def test_accepts_numbers_from_the_calculator():
    answer, _ = run(SEARCH, [("hitung", {"ekspresi": "4 * 15000"})], reply("Totalnya Rp60.000"))
    assert answer.perhitungan == ["4 * 15000 = 60000"]
    assert answer.jawaban == "Totalnya Rp60.000"


@pytest.mark.refusal
def test_must_search_before_answering():
    answer, _ = run(reply("Rp15.000"), SEARCH, reply("Rp15.000"))
    assert answer.panggilan_llm == 3


@pytest.mark.refusal
@pytest.mark.parametrize("bad_reply", [reply("Rp15.000", []), reply("Rp15.000", [9]), reply(""), [("jawab", {})]])
def test_sends_back_incomplete_answers(bad_reply):
    answer, _ = run(SEARCH, bad_reply, reply("Rp15.000"))
    assert (answer.panggilan_llm, answer.jawaban) == (3, "Rp15.000")


@pytest.mark.refusal
def test_must_search_before_saying_it_is_not_in_the_documents():
    answer, _ = run(refuse("tidak_ada_di_dokumen"), SEARCH, refuse("tidak_ada_di_dokumen"))
    assert answer.ditolak
    assert answer.panggilan_llm == 3


@pytest.mark.refusal
def test_refuses_advice_without_searching():
    answer, _ = run(refuse("meminta_saran"))
    assert answer.ditolak
    assert answer.panggilan_llm == 1


@pytest.mark.refusal
def test_refuses_when_no_answer_passes_the_checks():
    answer, llm = run(SEARCH, reply("Rp99.000"))
    assert (answer.ditolak, answer.jawaban, answer.panggilan_llm) == (True, UNSURE_MESSAGE, MAX_STEPS)
    assert llm.received[-1][1] == ["jawab", "tolak"]


def test_does_not_accept_an_answer_given_together_with_a_search():
    answer, llm = run(SEARCH + reply("Rp15.000"), reply("Rp15.000"))
    assert "Baca dulu" in llm.last_result()
    assert answer.panggilan_llm == 2


def test_compares_each_product_separately():
    retriever = FakeRetriever()
    compare = [("bandingkan_produk", {"pertanyaan": "biaya", "produk": ["bank-a", "bank-b"]})]
    answer = Agent(retriever, ScriptedLLM(compare, reply("Rp15.000", [1, 4])), PRODUCTS).answer("Mana yang lebih murah?")
    assert retriever.requests == [(CHUNKS_PER_COMPARED_PRODUCT, {"bank-a"}), (CHUNKS_PER_COMPARED_PRODUCT, {"bank-b"})]
    assert answer.sumber == [("bank-a", 1), ("bank-b", 1)]


def test_stops_searching_after_the_limit():
    answer, llm = run(SEARCH, SEARCH, reply("Rp15.000"))
    allowed = [allowed for _, allowed in llm.received]
    assert allowed == [None, None, ["hitung", "jawab", "tolak"]]
    assert "Pencarian sudah habis" in llm.last_result()
    assert answer.jawaban == "Rp15.000"


def test_a_wrong_product_code_does_not_use_up_a_search():
    wrong_code = [("cari_dokumen", {"pertanyaan": "biaya", "produk": "tidak-ada"})]
    _, llm = run(wrong_code, SEARCH, SEARCH, reply("Rp15.000"))
    assert llm.received[2][1] is None
    assert llm.received[3][1] == ["hitung", "jawab", "tolak"]
