"""Catatan pemakaian: berapa lama menjawab, alat apa yang dipakai, dan pertanyaan apa yang ditolak.

Disimpan di satu file SQLite (basis data kecil bawaan Python), jadi tidak perlu server tambahan.
"""

import json
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from src.answer import Answer

RECENT_REFUSALS = 20

CREATE_TABLE = """
CREATE TABLE IF NOT EXISTS pemakaian (
    waktu TEXT NOT NULL,              -- UTC
    mode TEXT NOT NULL,               -- rag atau agen
    pertanyaan TEXT NOT NULL,         -- data pribadi sudah disamarkan
    status TEXT NOT NULL,             -- dijawab, ditolak, atau gagal
    galat TEXT NOT NULL,              -- kosong kalau tidak gagal
    detik REAL NOT NULL,              -- yang dirasakan pengguna, termasuk menunggu kuota
    alat TEXT NOT NULL,               -- daftar JSON, berurutan; kosong untuk RAG
    panggilan_llm INTEGER NOT NULL,
    token_masuk INTEGER NOT NULL,
    token_keluar INTEGER NOT NULL
)"""


class UsageLog:
    def __init__(self, path: Path):
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        with closing(self._connect()) as connection:
            connection.execute(CREATE_TABLE)

    def _connect(self) -> sqlite3.Connection:
        # Tiap permintaan web berjalan di utas berbeda, dan koneksi SQLite tidak boleh dipakai lintas utas.
        return sqlite3.connect(self.path)

    def record_answer(self, mode: str, question: str, seconds: float, answer: Answer) -> None:
        status = "ditolak" if answer.ditolak else "dijawab"
        self._insert(mode, question, status, "", seconds, json.dumps(answer.alat), answer.panggilan_llm,
                     answer.token_masuk, answer.token_keluar)

    def record_failure(self, mode: str, question: str, seconds: float, error: Exception) -> None:
        self._insert(mode, question, "gagal", type(error).__name__, seconds, "[]", 0, 0, 0)

    def _insert(self, *values) -> None:
        row = (datetime.now(timezone.utc).isoformat(timespec="seconds"), *values)
        with closing(self._connect()) as connection, connection:
            connection.execute(f"INSERT INTO pemakaian VALUES ({', '.join('?' * len(row))})", row)

    def summary(self) -> dict:
        with closing(self._connect()) as connection:
            usage = pd.read_sql_query("SELECT * FROM pemakaian ORDER BY rowid", connection)
        refused = usage[usage["status"] == "ditolak"].tail(RECENT_REFUSALS).iloc[::-1]
        tools = usage["alat"].map(json.loads).explode().value_counts()
        return {
            "total": _describe(usage),
            "per_mode": {mode: _describe(group) for mode, group in usage.groupby("mode")},
            "alat": {name: int(count) for name, count in tools.items()},
            "pertanyaan_ditolak": refused[["waktu", "mode", "pertanyaan"]].to_dict("records"),
        }


def _describe(usage: pd.DataFrame) -> dict:
    """Permintaan yang gagal tidak ikut dihitung dalam waktu jawab, karena tidak menghasilkan jawaban."""
    finished = usage[usage["status"] != "gagal"]
    return {
        "pertanyaan": len(usage),
        "ditolak": int((usage["status"] == "ditolak").sum()),
        "gagal": int((usage["status"] == "gagal").sum()),
        "detik_median": _rounded(finished["detik"].median()),
        "detik_p95": _rounded(finished["detik"].quantile(0.95)),
        "panggilan_llm": _rounded(finished["panggilan_llm"].mean()),
        "token": _rounded((finished["token_masuk"] + finished["token_keluar"]).mean()),
    }


def _rounded(value: float) -> float | None:
    return None if pd.isna(value) else round(float(value), 2)
