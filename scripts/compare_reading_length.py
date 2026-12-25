"""Membandingkan banyaknya potongan yang dibaca LLM, disambung atau tidak, tanpa LLM.

Cara pakai (dari folder utama proyek, setelah build_index.py):
    python scripts/compare_reading_length.py
Hasil: reports/tables/reading_length_experiments.csv (satu baris per pengaturan)

Yang dipakai hanya 48 soal lama dalam dua gaya bahasa. Soal baru (N01-N60) sengaja tidak disentuh,
karena tugasnya menguji pengaturan yang terpilih di sini.
"""

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import config  # noqa: E402
from src.metrics import score_retrieval  # noqa: E402
from src.questions import load_questions  # noqa: E402
from src.retrieval import JoiningRetriever, load_retriever  # noqa: E402

CHUNK_COUNTS = [10, 20, 30, 40, 50]


def main() -> None:
    separate = load_retriever(config.VERSIONS["improved"])
    retrievers = {False: separate, True: JoiningRetriever(separate, separate.index.chunks)}
    rows = []
    for wording, everyday in [("mirip_dokumen", False), ("sehari_hari", True)]:
        questions = load_questions(everyday)
        for question in questions[questions["tipe"] != "tidak_ada_jawaban"].itertuples():
            for joined, retriever in retrievers.items():
                for k in CHUNK_COUNTS:
                    chunks = [result.chunk for result in retriever.search(question.pertanyaan, k)]
                    rows.append({"disambung": joined, "potongan": k, "bahasa": wording,
                                 "bukti_lengkap": score_retrieval(question, chunks)["kutipan_ada"],
                                 "huruf": sum(len(chunk.teks) for chunk in chunks)})
    detail = pd.DataFrame(rows)

    settings = ["disambung", "potongan"]
    table = detail.pivot_table(index=settings, columns="bahasa", values="bukti_lengkap", aggfunc="sum").astype(int)
    table["jumlah"] = table.sum(axis=1)
    table["huruf"] = detail.groupby(settings)["huruf"].mean().round().astype(int)
    table = table.reset_index()
    config.TABLES_DIR.mkdir(parents=True, exist_ok=True)
    table.to_csv(config.TABLES_DIR / "reading_length_experiments.csv", index=False)
    print(table.to_string(index=False))


if __name__ == "__main__":
    main()
