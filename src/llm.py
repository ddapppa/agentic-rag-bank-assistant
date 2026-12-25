"""Penghubung ke LLM. Kode lain hanya mengenal LLMClient, jadi penyedianya bisa diganti di sini saja."""

import hashlib
import json
import os
import threading
import time
from collections import deque
from collections.abc import Callable
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Protocol

import httpx2
from dotenv import load_dotenv
from google import genai
from google.genai import errors, types

from src import config

MODEL_PREFIXES = ("gemini-", "gemma-")
REQUESTS_PER_MINUTE = 12                     # batas paket gratis gemini-3.5-flash-lite adalah 15
MAX_ATTEMPTS = 5
FIRST_WAIT_SECONDS = 5
TIMEOUT_MILLISECONDS = 60_000
RETRY_CODES = {429, 500, 502, 503, 504}      # kuota per menit habis, atau server sedang sibuk


@dataclass(frozen=True)
class LLMResponse:
    teks: str
    token_masuk: int
    token_keluar: int
    detik: float


@dataclass(frozen=True)
class ToolCall:
    nama: str
    argumen: dict
    id: str | None = None


@dataclass(frozen=True)
class ToolResponse:
    panggilan: list[ToolCall]
    isi_model: str          # balasan asli dari penyedia; harus dikirim balik apa adanya pada langkah berikutnya
    token_masuk: int
    token_keluar: int
    detik: float


class LLMClient(Protocol):
    name: str

    def generate(self, system: str, prompt: str, schema: dict) -> LLMResponse:
        """Mengirim perintah dan mengembalikan jawaban berupa JSON sesuai schema."""
        ...

    def call_tools(self, system: str, messages: list[dict], tools: list[dict],
                   allowed: list[str] | None = None) -> ToolResponse:
        """Meminta LLM memilih alat. LLM selalu memanggil minimal satu alat.

        messages berisi percakapan berurutan, dengan salah satu bentuk ini:
            {"peran": "pengguna", "teks": ...}
            {"peran": "model", "isi": ToolResponse.isi_model}
            {"peran": "alat", "hasil": [{"id": ..., "nama": ..., "hasil": ...}]}
        allowed membatasi alat yang boleh dipilih pada langkah ini.
        """
        ...


class MissingApiKeyError(RuntimeError):
    pass


class InvalidModelNameError(RuntimeError):
    pass


class EmptyResponseError(RuntimeError):
    """LLM tidak mengembalikan isi, misalnya karena diblokir penyaring konten."""


class LLMUnavailableError(RuntimeError):
    """LLM tidak bisa dihubungi atau menolak permintaan, juga setelah dicoba lagi."""

    def __init__(self, message: str, code: int | None):
        super().__init__(message)
        self.code = code            # kode HTTP dari penyedia; None kalau koneksinya yang putus

    @property
    def quota_used_up(self) -> bool:
        return self.code == 429


class GeminiClient:
    def __init__(self, model: str | None = None, max_attempts: int = MAX_ATTEMPTS):
        load_dotenv(config.ROOT_DIR / ".env")
        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            raise MissingApiKeyError("GEMINI_API_KEY belum diisi. Salin .env.example menjadi .env, lalu isi kuncinya.")
        self.name = model or os.getenv("GEMINI_MODEL") or config.DEFAULT_GEMINI_MODEL
        if not self.name.startswith(MODEL_PREFIXES):
            # Isinya sengaja tidak ditampilkan: bisa jadi kunci API yang tertempel di baris yang salah.
            raise InvalidModelNameError("GEMINI_MODEL di file .env bukan nama model Gemini. Hapus baris itu.")
        self._client = genai.Client(api_key=api_key,
                                    http_options=types.HttpOptions(timeout=TIMEOUT_MILLISECONDS))
        self._max_attempts = max_attempts
        self._request_times: deque[float] = deque()
        self._quota_lock = threading.Lock()         # aplikasi web melayani beberapa permintaan sekaligus

    def generate(self, system: str, prompt: str, schema: dict) -> LLMResponse:
        settings = types.GenerateContentConfig(system_instruction=system, response_mime_type="application/json",
                                               response_json_schema=schema)
        response, seconds = self._send(prompt, settings)
        if not response.text:
            raise EmptyResponseError("LLM mengembalikan jawaban kosong")
        return LLMResponse(response.text, *_token_counts(response), seconds)

    def call_tools(self, system: str, messages: list[dict], tools: list[dict],
                   allowed: list[str] | None = None) -> ToolResponse:
        declarations = [types.FunctionDeclaration(name=tool["name"], description=tool["description"],
                                                  parameters_json_schema=tool["parameters"]) for tool in tools]
        choice = types.FunctionCallingConfig(mode=types.FunctionCallingConfigMode.ANY, allowed_function_names=allowed)
        settings = types.GenerateContentConfig(
            system_instruction=system, tools=[types.Tool(function_declarations=declarations)],
            tool_config=types.ToolConfig(function_calling_config=choice),
            automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True))
        response, seconds = self._send([_to_content(message) for message in messages], settings)
        if not response.function_calls:
            raise EmptyResponseError("LLM tidak memanggil alat apa pun")
        calls = [ToolCall(call.name, dict(call.args or {}), call.id) for call in response.function_calls]
        content = response.candidates[0].content.model_dump_json(exclude_none=True)
        return ToolResponse(calls, content, *_token_counts(response), seconds)

    def _send(self, contents, settings: types.GenerateContentConfig) -> tuple[types.GenerateContentResponse, float]:
        """Mengirim permintaan dan mencoba lagi kalau gagal sementara. Waktu menunggu tidak ikut dihitung."""
        for attempt in range(1, self._max_attempts + 1):
            self._wait_for_quota()
            start = time.perf_counter()
            try:
                response = self._client.models.generate_content(model=self.name, contents=contents, config=settings)
                return response, round(time.perf_counter() - start, 3)
            except (errors.APIError, httpx2.TransportError) as error:
                code = None if isinstance(error, httpx2.TransportError) else error.code
                temporary = code is None or code in RETRY_CODES
                if not temporary or attempt == self._max_attempts:
                    raise LLMUnavailableError(str(error), code) from error
                time.sleep(FIRST_WAIT_SECONDS * 2 ** (attempt - 1))
        raise AssertionError("tidak pernah sampai di sini")

    def _wait_for_quota(self) -> None:
        """Menunggu kalau permintaan dalam satu menit terakhir sudah mencapai batas."""
        with self._quota_lock:
            now = time.monotonic()
            while self._request_times and now - self._request_times[0] >= 60:
                self._request_times.popleft()
            if len(self._request_times) >= REQUESTS_PER_MINUTE:
                time.sleep(60 - (now - self._request_times.popleft()))
            self._request_times.append(time.monotonic())


class CachedClient:
    """Menyimpan setiap jawaban ke file. Pengujian yang terhenti karena kuota habis bisa dilanjutkan besok."""

    def __init__(self, client: LLMClient, folder: Path = config.LLM_CACHE_DIR):
        self.client = client
        self.name = client.name
        self.folder = folder

    def generate(self, system: str, prompt: str, schema: dict) -> LLMResponse:
        saved = self._remember([self.name, system, prompt, schema],
                               lambda: self.client.generate(system, prompt, schema))
        return LLMResponse(**saved)

    def call_tools(self, system: str, messages: list[dict], tools: list[dict],
                   allowed: list[str] | None = None) -> ToolResponse:
        saved = self._remember([self.name, system, messages, tools, allowed],
                               lambda: self.client.call_tools(system, messages, tools, allowed))
        return ToolResponse(**{**saved, "panggilan": [ToolCall(**call) for call in saved["panggilan"]]})

    def _remember(self, request: list, ask: Callable[[], LLMResponse | ToolResponse]) -> dict:
        key = json.dumps(request, ensure_ascii=False, sort_keys=True)
        path = self.folder / f"{hashlib.sha256(key.encode('utf-8')).hexdigest()}.json"
        if not path.exists():
            self.folder.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(asdict(ask()), ensure_ascii=False), encoding="utf-8")
        return json.loads(path.read_text(encoding="utf-8"))


def _token_counts(response: types.GenerateContentResponse) -> tuple[int, int]:
    """Token berpikir ikut dihitung sebagai token keluar, sama seperti cara Google menagihnya."""
    usage = response.usage_metadata or types.GenerateContentResponseUsageMetadata()
    return usage.prompt_token_count or 0, (usage.candidates_token_count or 0) + (usage.thoughts_token_count or 0)


def _to_content(message: dict) -> types.Content:
    if message["peran"] == "model":
        return types.Content.model_validate_json(message["isi"])
    if message["peran"] == "pengguna":
        return types.Content(role="user", parts=[types.Part(text=message["teks"])])
    parts = [types.Part(function_response=types.FunctionResponse(id=result["id"], name=result["nama"],
                                                                 response={"hasil": result["hasil"]}))
             for result in message["hasil"]]
    return types.Content(role="user", parts=parts)
