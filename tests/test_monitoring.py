"""Ringkasan pemakaian dan penyamaran data pribadi."""

import pytest

from app.monitoring import UsageLog
from app.privacy import mask_personal_data
from src.answer import Answer


def test_failures_do_not_count_as_answer_time(tmp_path):
    log = UsageLog(tmp_path / "monitoring.sqlite")
    log.record_answer("rag", "Berapa biayanya?", 1.0, Answer("Rp5.000", False, [], [], 1000, 50, 1.0))
    log.record_answer("agen", "Saham apa?", 3.0,
                      Answer("Maaf.", True, [], [], 1000, 50, 3.0, alat=["cari_dokumen", "cari_dokumen", "tolak"]))
    log.record_failure("agen", "Berapa bunganya?", 70.0, RuntimeError("putus"))
    summary = log.summary()
    total = summary["total"]
    assert (total["pertanyaan"], total["ditolak"], total["gagal"], total["detik_median"]) == (3, 1, 1, 2.0)
    assert summary["alat"] == {"cari_dokumen": 2, "tolak": 1}
    assert [row["pertanyaan"] for row in summary["pertanyaan_ditolak"]] == ["Saham apa?"]


@pytest.mark.parametrize("text, expected", [
    ("NIK 3404011205990001", "NIK [nomor]"),
    ("telepon 0812-3456-7890", "telepon [nomor]"),
    ("kartu 4111 1111 1111 1111", "kartu [nomor]"),
    ("kirim ke budi.s@contoh.co.id", "kirim ke [email]"),
    ("pinjaman 1500000000", "pinjaman 1500000000"),
    ("Rp1.500.000.000 tahun 2025-2026", "Rp1.500.000.000 tahun 2025-2026"),
])
def test_masks_personal_data_but_not_amounts(text, expected):
    assert mask_personal_data(text) == expected
