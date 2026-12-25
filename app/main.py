"""Aplikasi web: halaman chat, API, dan halaman pemantauan.

Cara menjalankan (dari folder utama proyek, setelah build_index.py dan mengisi .env):
    python -m uvicorn app.main:app
Lalu buka http://127.0.0.1:8000. Penjelasan API ada di http://127.0.0.1:8000/docs
"""

from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path
from typing import Annotated

import pandas as pd
from fastapi import APIRouter, Depends, FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app.schemas import MAX_QUESTION_LENGTH, Question, Reply
from app.service import STEP_NAMES, Assistant, load_assistant
from src.llm import EmptyResponseError, LLMUnavailableError

APP_DIR = Path(__file__).resolve().parent

EXAMPLES = [
    "Berapa biaya penutupan rekening Tahapan BCA?",
    "Bandingkan jangka waktu (tenor) maksimal KPR Kendali OCBC, KPR Bank Shinhan, dan KPR J Trust Bank.",
    "Berapa biaya provisi KPR Kendali OCBC untuk pinjaman Rp500 juta dengan tenor 15 tahun?",
    "KPR mana yang paling bagus untuk saya?",
]

QUOTA_MESSAGE = ("Kuota gratis Gemini sedang habis. Coba lagi beberapa menit lagi. "
                 "Kalau masih gagal, kuota hariannya pulih sekitar pukul 15.00 WIB.")
UNAVAILABLE_MESSAGE = "Gemini tidak memberi jawaban. Periksa koneksi internet dan kunci API-nya, lalu coba lagi."


def format_number(value: float | None, digits: int = 0) -> str:
    """Angka dengan titik ribuan dan koma desimal, atau tanda hubung kalau belum ada datanya."""
    return "–" if value is None else f"{value:,.{digits}f}".translate(str.maketrans(",.", ".,"))


def format_time(utc_time: str) -> str:
    return datetime.fromisoformat(utc_time).astimezone().strftime("%d/%m/%Y %H:%M")


router = APIRouter()
templates = Jinja2Templates(directory=APP_DIR / "templates")
templates.env.filters |= {"number": format_number, "local_time": format_time}


def current_assistant(request: Request) -> Assistant:
    return request.app.state.assistant


CurrentAssistant = Annotated[Assistant, Depends(current_assistant)]


@router.get("/", response_class=HTMLResponse)
def chat_page(request: Request, assistant: CurrentAssistant):
    return templates.TemplateResponse(request, "index.html", {
        "document_groups": group_documents(assistant.documents), "document_count": len(assistant.documents),
        "examples": EXAMPLES, "max_length": MAX_QUESTION_LENGTH,
    })


@router.get("/monitoring", response_class=HTMLResponse)
def monitoring_page(request: Request, assistant: CurrentAssistant):
    return templates.TemplateResponse(request, "monitoring.html",
                                      {"summary": assistant.log.summary(), "step_names": STEP_NAMES})


@router.post("/api/ask")
def ask(question: Question, assistant: CurrentAssistant) -> Reply:
    return assistant.ask(question.pertanyaan, question.mode)


@router.get("/api/stats")
def stats(assistant: CurrentAssistant) -> dict:
    return assistant.log.summary()


@router.get("/health")
def health(assistant: CurrentAssistant) -> dict:
    return {"status": "ok", "dokumen": len(assistant.documents)}


def llm_failed(request: Request, error: Exception) -> JSONResponse:
    quota_used_up = isinstance(error, LLMUnavailableError) and error.quota_used_up
    return JSONResponse({"detail": QUOTA_MESSAGE if quota_used_up else UNAVAILABLE_MESSAGE}, status_code=503)


def group_documents(documents: pd.DataFrame) -> dict[str, list[dict]]:
    """Daftar dokumen untuk panel samping, dikelompokkan seperti "KPR" atau "Asuransi jiwa"."""
    names = documents["kategori"].where(documents["sektor"] != "asuransi", "asuransi " + documents["kategori"])
    names = names.str[:1].str.upper() + names.str[1:]
    return {name: group.to_dict("records") for name, group in documents.groupby(names, sort=False)}


def create_app(assistant: Assistant | None = None) -> FastAPI:
    """Tanpa assistant, model dan indeks dimuat saat aplikasi menyala. Tes mengisinya dengan sistem tiruan."""
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.assistant = assistant or load_assistant()
        yield

    app = FastAPI(title="Asisten Dokumen Bank dan Asuransi", lifespan=lifespan)
    app.mount("/static", StaticFiles(directory=APP_DIR / "static"), name="static")
    app.include_router(router)
    app.add_exception_handler(LLMUnavailableError, llm_failed)
    app.add_exception_handler(EmptyResponseError, llm_failed)
    return app


app = create_app()
