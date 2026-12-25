"""Soal uji: versi bahasa sehari-hari harus lengkap dan benar-benar berbeda kata-katanya."""

from src.questions import load_questions


def test_everyday_version_only_changes_the_wording():
    original, everyday = load_questions(), load_questions(everyday=True)
    assert len(everyday) == 60
    assert (original["pertanyaan"] != everyday["pertanyaan"]).all()
    unchanged = original.columns.drop("pertanyaan")
    assert original[unchanged].equals(everyday[unchanged])
