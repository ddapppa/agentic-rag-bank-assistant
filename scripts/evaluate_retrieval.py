"""Mengukur pencarian dokumen dengan soal yang jawabannya ada di dokumen (tanpa LLM).

Cara pakai (dari folder utama proyek, setelah build_index.py):
    python scripts/evaluate_retrieval.py --versi improved
    python scripts/evaluate_retrieval.py --versi improved --sehari-hari    soal yang sama dalam bahasa sehari-hari
Hasil: reports/tables/retrieval_<versi>.csv dan retrieval_<versi>_per_question.csv, dengan akhiran _everyday
untuk bahasa sehari-hari
"""

import argparse
import sys
import time
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import config  # noqa: E402
from src.metrics import score_retrieval  # noqa: E402
from src.questions import load_questions  # noqa: E402
from src.retrieval import load_retriever  # noqa: E402

K_VALUES = [1, 3, 5, 10, 20]
MEASURES = ["dokumen_benar", "halaman_benar", "kutipan_ada"]


def main(version: config.SearchVersion, everyday: bool) -> None:
    questions = load_questions(everyday)
    questions = questions[questions["tipe"] != "tidak_ada_jawaban"]
    retriever = load_retriever(version)
    retriever.search("pemanasan", 1)  # pencarian pertama selalu lebih lambat, jadi tidak ikut diukur

    rows = []
    for question in questions.itertuples():
        start = time.perf_counter()
        results = retriever.search(question.pertanyaan, max(K_VALUES))
        milliseconds = (time.perf_counter() - start) * 1000
        chunks = [result.chunk for result in results]
        for k in K_VALUES:
            rows.append({"id": question.id, "tipe": question.tipe, "k": k, **score_retrieval(question, chunks[:k]),
                         "milidetik": round(milliseconds, 1),
                         "ditemukan": "; ".join(f"{c.doc_id}:{c.halaman}" for c in chunks[:k])})
    detail = pd.DataFrame(rows)

    per_type = detail.groupby(["tipe", "k"])[MEASURES].mean()
    overall = pd.concat({"semua": detail.groupby("k")[MEASURES].mean()}, names=["tipe"])
    summary = pd.concat([overall, per_type]).mul(100).round(1).reset_index()
    summary.insert(2, "jumlah_soal", summary["tipe"].map(questions["tipe"].value_counts()).fillna(len(questions)).astype(int))

    config.TABLES_DIR.mkdir(parents=True, exist_ok=True)
    table = f"retrieval_{version.name}" + ("_everyday" if everyday else "")
    summary.to_csv(config.TABLES_DIR / f"{table}.csv", index=False)
    detail.to_csv(config.TABLES_DIR / f"{table}_per_question.csv", index=False)
    print(summary.to_string(index=False))
    print(f"Waktu cari: median {detail['milidetik'].median():.0f} ms per pertanyaan")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--versi", choices=config.VERSIONS, required=True, help="versi pencarian")
    parser.add_argument("--sehari-hari", action="store_true", help="memakai soal versi bahasa sehari-hari")
    arguments = parser.parse_args()
    main(config.VERSIONS[arguments.versi], arguments.sehari_hari)
