"""Mengukur pencarian dokumen dengan soal yang jawabannya ada di dokumen (tanpa LLM).

Cara pakai (dari folder utama proyek, setelah build_index.py):
    python scripts/evaluate_retrieval.py --versi improved
    python scripts/evaluate_retrieval.py --versi improved --sehari-hari    soal yang sama dalam bahasa sehari-hari
    python scripts/evaluate_retrieval.py --versi improved --soal-baru      60 soal lain (N01-N60)
Hasil: reports/tables/retrieval_<versi>.csv dan retrieval_<versi>_per_question.csv, dengan akhiran _everyday
untuk bahasa sehari-hari dan _new untuk soal baru. Kolom huruf adalah panjang teks yang diberikan ke LLM.
"""

import argparse
import sys
import time
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import config  # noqa: E402
from src.chunks import Chunk  # noqa: E402
from src.metrics import score_retrieval  # noqa: E402
from src.questions import load_questions  # noqa: E402
from src.retrieval import Retriever, load_retriever  # noqa: E402

K_VALUES = [1, 3, 5, 10, 20]
MEASURES = ["dokumen_benar", "halaman_benar", "kutipan_ada"]


def timed_search(retriever: Retriever, question: str, k: int) -> tuple[list[Chunk], float]:
    start = time.perf_counter()
    chunks = [result.chunk for result in retriever.search(question, k)]
    return chunks, round((time.perf_counter() - start) * 1000, 1)


def summarize(detail: pd.DataFrame) -> pd.DataFrame:
    """Persen soal yang berhasil dan rata-rata panjang bacaannya, untuk semua soal lalu per jenis soal."""
    rows = pd.concat([detail.assign(tipe="semua"), detail.sort_values("tipe", kind="stable")])
    groups = rows.groupby(["tipe", "k"], sort=False)
    summary = groups[MEASURES].mean().mul(100).round(1)
    summary.insert(0, "jumlah_soal", groups.size())
    summary["huruf"] = groups["huruf"].mean().round().astype(int)
    return summary.reset_index()


def main(version: config.SearchVersion, everyday: bool, new: bool) -> None:
    questions = load_questions(everyday, new, version.layout)
    questions = questions[questions["tipe"] != "tidak_ada_jawaban"]
    retriever = load_retriever(version)
    retriever.search("pemanasan", 1)  # pencarian pertama selalu lebih lambat, jadi tidak ikut diukur

    # Dokumen utuh tidak bergantung pada jumlah potongan, jadi cukup diukur sekali.
    k_values = [version.top_k] if version.whole_documents else sorted({*K_VALUES, version.top_k})
    rows = []
    for question in questions.itertuples():
        longest, milliseconds = timed_search(retriever, question.pertanyaan, max(k_values))
        for k in k_values:
            chunks = longest[:k]
            if version.join_neighbors:      # hasil yang sudah disambung tidak bisa dipangkas, jadi dicari lagi
                chunks, milliseconds = timed_search(retriever, question.pertanyaan, k)
            rows.append({"id": question.id, "tipe": question.tipe, "k": k, **score_retrieval(question, chunks),
                         "huruf": sum(len(chunk.teks) for chunk in chunks), "milidetik": milliseconds,
                         "ditemukan": "; ".join(f"{c.doc_id}:{c.halaman}" for c in chunks)})
    detail = pd.DataFrame(rows)
    summary = summarize(detail)

    config.TABLES_DIR.mkdir(parents=True, exist_ok=True)
    table = f"retrieval_{version.name}" + ("_everyday" if everyday else "_new" if new else "")
    summary.to_csv(config.TABLES_DIR / f"{table}.csv", index=False)
    detail.to_csv(config.TABLES_DIR / f"{table}_per_question.csv", index=False)
    print(summary.to_string(index=False))
    print(f"Waktu cari: median {detail['milidetik'].median():.0f} ms per pertanyaan")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--versi", choices=config.VERSIONS, required=True, help="versi pencarian")
    question_set = parser.add_mutually_exclusive_group()
    question_set.add_argument("--sehari-hari", action="store_true", help="memakai soal versi bahasa sehari-hari")
    question_set.add_argument("--soal-baru", action="store_true", help="memakai 60 soal baru (N01-N60)")
    arguments = parser.parse_args()
    main(config.VERSIONS[arguments.versi], arguments.sehari_hari, arguments.soal_baru)
