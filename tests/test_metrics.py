"""Penilaian hasil pencarian dan uji selisih dua versi."""

from types import SimpleNamespace

import pandas as pd
import pytest

from src.chunks import Chunk
from src.metrics import confidence_interval, mcnemar, score_retrieval

QUESTION = SimpleNamespace(sumber="raya:2", sumber_lain="", bukti="Biaya Administrasi per Bulan Rp5.000")


def test_table_separators_do_not_hide_the_evidence():
    row = Chunk("raya:2:0", "raya", 2, "Biaya Administrasi per Bulan | Rp5.000 | Pembuatan Kartu | Rp0")
    assert all(score_retrieval(QUESTION, [row]).values())


def test_the_same_sentence_in_another_document_is_not_evidence():
    other = Chunk("bca:2:0", "bca", 2, "Biaya Administrasi per Bulan Rp5.000")
    assert not any(score_retrieval(QUESTION, [other]).values())


@pytest.mark.parametrize("better, worse, p_value", [(0, 0, 1), (3, 0, 0.25), (7, 0, 0.015625), (4, 3, 1)])
def test_mcnemar_looks_only_at_questions_that_changed(better, worse, p_value):
    unchanged = 40
    before = pd.Series([False] * better + [True] * worse + [True] * unchanged)
    after = pd.Series([True] * better + [False] * worse + [True] * unchanged)
    assert mcnemar(before, after) == (better, worse, pytest.approx(p_value))


@pytest.mark.parametrize("correct, total, low, high", [(48, 50, 0.865, 0.989), (43, 50, 0.738, 0.930), (12, 12, 0.757, 1.0)])
def test_confidence_interval_is_wide_for_few_questions(correct, total, low, high):
    assert confidence_interval(correct, total) == (pytest.approx(low, abs=0.001), pytest.approx(high, abs=0.001))
