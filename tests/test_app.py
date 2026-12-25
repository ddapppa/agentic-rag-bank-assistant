"""Aplikasi web, diuji dengan sistem tiruan: tanpa model pencarian dan tanpa Gemini."""

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app.main import QUOTA_MESSAGE, create_app, format_number
from app.monitoring import UsageLog
from app.schemas import MAX_QUESTION_LENGTH
from app.service import Assistant, display_title
from src.answer import Answer
from src.chunks import Chunk
from src.llm import LLMUnavailableError

DOCUMENTS = pd.DataFrame([{"doc_id": "bank-a", "perusahaan": "Bank A", "sektor": "bank", "kategori": "tabungan",
                           "produk": "Tabungan", "url": "https://contoh.id/a.pdf"}])
QUOTES = [Chunk(f"bank-a:{page}:1", "bank-a", page, "Biaya Rp5.000", "Bank A Tabungan") for page in (1, 2)]
ANSWERED = Answer("Biayanya Rp5.000 [2]", False, [("bank-a", 2)], QUOTES, 1000, 50, 1.0, alat=["cari_dokumen", "jawab"])
REFUSED = Answer("Maaf, tidak ada di dokumen.", True, [], QUOTES, 1000, 20, 1.0)


class FakeSystem:
    def __init__(self, result):
        self.result = result
        self.questions = []

    def answer(self, question):
        self.questions.append(question)
        if isinstance(self.result, Exception):
            raise self.result
        return self.result


@pytest.fixture
def systems():
    return {"rag": FakeSystem(REFUSED), "agen": FakeSystem(ANSWERED)}


@pytest.fixture
def client(systems, tmp_path):
    assistant = Assistant(systems, DOCUMENTS, UsageLog(tmp_path / "monitoring.sqlite"))
    with TestClient(create_app(assistant)) as client:
        yield client


def ask(client, question="Berapa biayanya?", mode="agen"):
    return client.post("/api/ask", json={"pertanyaan": question, "mode": mode})


def test_answers_with_a_link_to_the_cited_page(client):
    reply = ask(client).json()
    assert reply["jawaban"] == "Biayanya Rp5.000 [1]"
    assert reply["sumber"] == [{"judul": "Bank A Tabungan", "halaman": 2, "url": "https://contoh.id/a.pdf#page=2"}]
    assert reply["langkah"] == ["cari dokumen", "jawab"]


def test_hides_personal_data_from_the_llm_and_the_log(client, systems):
    ask(client, "NIK saya 3404011205990001, berapa bunganya?", "rag")
    assert systems["rag"].questions == ["NIK saya [nomor], berapa bunganya?"]
    assert client.get("/api/stats").json()["pertanyaan_ditolak"][0]["pertanyaan"] == "NIK saya [nomor], berapa bunganya?"


def test_says_when_the_free_quota_is_used_up(client, systems):
    systems["agen"].result = LLMUnavailableError("habis", 429)
    response = ask(client)
    assert (response.status_code, response.json()["detail"]) == (503, QUOTA_MESSAGE)
    assert client.get("/api/stats").json()["total"]["gagal"] == 1


@pytest.mark.parametrize("question, mode", [
    ("", "rag"), ("  a  ", "rag"), ("a" * (MAX_QUESTION_LENGTH + 1), "rag"), ("Berapa biayanya?", "lain"),
])
def test_rejects_invalid_requests(client, question, mode):
    assert ask(client, question, mode).status_code == 422


def test_monitoring_shows_refused_questions_as_plain_text(client):
    ask(client, "<script>alert(1)</script> saham apa?", "rag")
    page = client.get("/monitoring").text
    assert "&lt;script&gt;alert(1)&lt;/script&gt; saham apa?" in page
    assert "<script>alert" not in page


@pytest.mark.parametrize("company, product, expected", [
    ("BCA", "Kartu Kredit BCA", "Kartu Kredit BCA"),
    ("OCBC", "KPR Kendali", "OCBC KPR Kendali"),
    ("Zurich Syariah", "Motopro Syariah", "Zurich Syariah Motopro Syariah"),      # "Syariah" saja belum menyebut Zurich
])
def test_does_not_repeat_the_company_name(company, product, expected):
    assert display_title(company, product) == expected


def test_formats_numbers_the_indonesian_way():
    assert [format_number(8208.4), format_number(1.25, 1), format_number(None)] == ["8.208", "1,2", "–"]


def test_pages_open(client):
    assert "Bank A Tabungan" in client.get("/").text
    assert "Belum ada pertanyaan" in client.get("/monitoring").text
    assert client.get("/static/js/chat.js").status_code == 200
    assert client.get("/health").json() == {"status": "ok", "dokumen": 1}
