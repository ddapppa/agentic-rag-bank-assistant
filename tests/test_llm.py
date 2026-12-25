"""Penghubung Gemini: mencoba lagi saat gagal, menjaga batas kuota, dan menyimpan jawaban. Tanpa jaringan."""

import httpx2
import pytest
from google.genai import errors, types

from src import llm

ANSWER = types.GenerateContentResponse(candidates=[types.Candidate(content=types.Content(
    role="model", parts=[types.Part(text='{"jawaban": "Rp500.000"}')]))])


class FakeGoogle:
    """Mengembalikan jawaban atau galat sesuai urutan yang ditentukan."""

    def __init__(self, events):
        self.events = list(events)
        self.models = self

    def generate_content(self, **request):
        event = self.events.pop(0)
        if isinstance(event, Exception):
            raise event
        return event


@pytest.fixture
def waits(monkeypatch):
    """Lama setiap jeda dicatat, tetapi tidak benar-benar menunggu."""
    recorded = []
    monkeypatch.setattr(llm.time, "sleep", recorded.append)
    return recorded


@pytest.fixture
def connect(monkeypatch, waits):
    monkeypatch.setattr(llm, "load_dotenv", lambda path: None)
    monkeypatch.setenv("GEMINI_API_KEY", "bukan-kunci-asli")
    monkeypatch.delenv("GEMINI_MODEL", raising=False)

    def connect_to(*events):
        monkeypatch.setattr(llm.genai, "Client", lambda **settings: FakeGoogle(events))
        return llm.GeminiClient()

    return connect_to


def google_error(code):
    return errors.APIError(code, {"error": {"code": code, "message": "tiruan", "status": "TIRUAN"}})


def test_retries_temporary_failures(connect, waits):
    client = connect(google_error(429), httpx2.ReadTimeout("lama"), google_error(503), ANSWER)
    assert client.generate("sistem", "pertanyaan", {}).teks == '{"jawaban": "Rp500.000"}'
    assert waits == [5, 10, 20]


def test_does_not_retry_a_rejected_request(connect, waits):
    with pytest.raises(llm.LLMUnavailableError) as error:
        connect(google_error(400), ANSWER).generate("sistem", "pertanyaan", {})
    assert error.value.code == 400
    assert waits == []


@pytest.mark.parametrize("failure, quota_used_up", [(google_error(429), True), (httpx2.ConnectError("putus"), False)])
def test_gives_up_after_the_last_attempt(connect, waits, failure, quota_used_up):
    client = connect(*[failure] * llm.MAX_ATTEMPTS, ANSWER)
    with pytest.raises(llm.LLMUnavailableError) as error:
        client.generate("sistem", "pertanyaan", {})
    assert error.value.quota_used_up is quota_used_up
    assert len(waits) == llm.MAX_ATTEMPTS - 1


def test_waits_when_the_minute_quota_is_used_up(connect, waits):
    client = connect(*[ANSWER] * (llm.REQUESTS_PER_MINUTE + 1))
    for _ in range(llm.REQUESTS_PER_MINUTE):
        client.generate("sistem", "pertanyaan", {})
    assert waits == []
    client.generate("sistem", "pertanyaan", {})
    assert len(waits) == 1


def test_keeps_the_thought_signature_for_the_next_step(connect):
    call = types.Part(function_call=types.FunctionCall(id="1", name="hitung", args={"ekspresi": "1 + 1"}),
                      thought_signature=b"\x00\xfftanda")
    google_answer = types.GenerateContentResponse(
        candidates=[types.Candidate(content=types.Content(role="model", parts=[call]))])
    tools = [{"name": "hitung", "description": "Kalkulator", "parameters": {"type": "object", "properties": {}}}]
    response = connect(google_answer).call_tools("sistem", [{"peran": "pengguna", "teks": "1 + 1?"}], tools)
    assert response.panggilan == [llm.ToolCall("hitung", {"ekspresi": "1 + 1"}, "1")]
    sent_back = llm._to_content({"peran": "model", "isi": response.isi_model})
    assert sent_back.parts[0].thought_signature == b"\x00\xfftanda"


def test_does_not_show_a_key_pasted_on_the_model_line(connect, monkeypatch):
    monkeypatch.setenv("GEMINI_MODEL", "isi-yang-salah-tempat")
    with pytest.raises(llm.InvalidModelNameError) as error:
        connect(ANSWER)
    assert "isi-yang-salah-tempat" not in str(error.value)


def test_asks_only_once_for_the_same_question(connect, tmp_path):
    client = llm.CachedClient(connect(ANSWER), tmp_path)
    first = client.generate("sistem", "pertanyaan", {})
    assert client.generate("sistem", "pertanyaan", {}) == first
