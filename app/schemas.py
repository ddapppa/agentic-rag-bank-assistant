"""Bentuk data yang diterima dan dikirim API."""

from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints

MAX_QUESTION_LENGTH = 500

QuestionText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=MAX_QUESTION_LENGTH)]


class Question(BaseModel):
    pertanyaan: QuestionText
    mode: Literal["rag", "agen"] = "rag"


class Source(BaseModel):
    judul: str
    halaman: int
    url: str = Field(description="PDF resmi di situs penerbit, langsung ke halamannya.")


class Reply(BaseModel):
    jawaban: str = Field(description="Tanda seperti [1] menunjuk ke urutan di sumber.")
    ditolak: bool
    sumber: list[Source]
    langkah: list[str] = Field(description="Alat yang dipakai agen, berurutan. Kosong untuk RAG.")
    perhitungan: list[str]
    detik: float
