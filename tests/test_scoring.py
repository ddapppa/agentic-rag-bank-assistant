"""Membaca angka Indonesia dan mencocokkan jawaban dengan kuncinya."""

import pytest

from src.numeric import numbers_in, unsupported_numbers
from src.scoring import matches_key


@pytest.mark.parametrize("text, expected", [
    ("Rp3 juta", {"3000000"}),
    ("Rp17.000", {"17000"}),
    ("bunga 1,75% per bulan", {"1.75%"}),
    ("Rp0 [3], Rp50.000 [5, 7]", {"0", "50000"}),       # [3] adalah nomor sumber, bukan angka jawaban
])
def test_reads_indonesian_numbers(text, expected):
    assert numbers_in(text) == expected


def test_finds_numbers_that_are_not_in_the_sources():
    answer = "1. Biaya provisi Rp5.000\n2. Total Rp9.000"
    assert unsupported_numbers(answer, ["Biaya provisi 5.000"]) == {"9000"}


@pytest.mark.parametrize("answer, key, expected", [
    ("Dendanya 1%, paling banyak Rp100.000", "1%;100000", True),
    ("Dendanya 1%", "1%;100000", False),
    ("Biayanya gratis", "0|gratis", True),
    ("Chubb 31 hari dan Hanwha 30 hari, Allianz tidak ditemukan", "31;30", False),
])
def test_matches_key(answer, key, expected):
    assert matches_key(answer, key) is expected
