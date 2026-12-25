"""Soal uji: versi bahasa sehari-hari dan soal baru harus lengkap dan benar-benar berbeda dari soal aslinya."""

import pandas as pd

from src.questions import load_questions


def test_everyday_version_only_changes_the_wording():
    original, everyday = load_questions(), load_questions(everyday=True)
    assert len(everyday) == 60
    assert (original["pertanyaan"] != everyday["pertanyaan"]).all()
    unchanged = original.columns.drop("pertanyaan")
    assert original[unchanged].equals(everyday[unchanged])


def test_new_questions_do_not_repeat_the_old_ones():
    new, old = load_questions(new=True), pd.concat([load_questions(), load_questions(everyday=True)])
    assert len(new) == 60
    assert not set(new["id"]) & set(old["id"])
    assert not set(new["pertanyaan"]) & set(old["pertanyaan"])
    has_answer = new["tipe"] != "tidak_ada_jawaban"
    assert (new.loc[has_answer, ["kunci", "sumber", "bukti"]] != "").all(axis=None)
    assert (new.loc[~has_answer, ["kunci", "sumber", "bukti"]] == "").all(axis=None)
