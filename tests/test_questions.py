"""Soal uji: versi bahasa sehari-hari dan soal baru harus lengkap dan benar-benar berbeda dari soal aslinya."""

import pandas as pd

from src import config
from src.questions import load_questions, parse_quotes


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


def test_layout_evidence_replaces_every_quote_of_a_question():
    adjusted = pd.read_csv(config.LAYOUT_EVIDENCE_CSV, dtype=str)
    assert adjusted["id"].is_unique
    original = pd.concat([load_questions(), load_questions(new=True)]).set_index("id")["bukti"]
    for row in adjusted.itertuples():
        assert row.bukti != original[row.id]
        assert len(parse_quotes(row.bukti)) == len(parse_quotes(original[row.id]))
    everyday = load_questions(everyday=True, layout=True).set_index("id")["bukti"]
    assert everyday["Q11"] == adjusted.set_index("id")["bukti"]["Q11"]
