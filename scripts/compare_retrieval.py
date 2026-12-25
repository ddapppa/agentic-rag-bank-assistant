"""Membandingkan ukuran potongan, nama produk, dan cara mencari, tanpa LLM.

Cara pakai (dari folder utama proyek, setelah download_documents.py):
    python scripts/compare_retrieval.py
Hasil: reports/tables/retrieval_experiments.csv (satu baris per pengaturan)

Supaya adil, setiap pengaturan memberi jumlah huruf yang sama ke LLM, bukan jumlah potongan yang sama.
"""

import sys
from itertools import product
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import config  # noqa: E402
from src.metrics import score_retrieval  # noqa: E402
from src.questions import load_questions  # noqa: E402
from src.retrieval import DenseRetriever, Embedder, HybridRetriever, build_index  # noqa: E402

CHUNKS = [(400, 80), (800, 150), (1200, 200), (1500, 250)]
CONTEXT_CHARACTERS = [4000, 8000]
SPLITS = 2000


def evaluate(questions: pd.DataFrame, embedder: Embedder) -> pd.DataFrame:
    """Satu baris per soal dan pengaturan."""
    rows = []
    for (size, overlap), with_name in product(CHUNKS, [False, True]):
        index = build_index(config.SearchVersion("percobaan", size, overlap, with_name, False, 0), embedder)
        for label, retriever in [("makna", DenseRetriever(embedder, index)), ("gabungan", HybridRetriever(embedder, index))]:
            for question in questions.itertuples():
                chunks = [result.chunk for result in retriever.search(question.pertanyaan, max(CONTEXT_CHARACTERS) // size)]
                for characters in CONTEXT_CHARACTERS:
                    k = characters // size
                    rows.append({"ukuran_potongan": size, "nama_produk": with_name, "pencarian": label, "k": k,
                                 "huruf_ke_llm": characters, "id": question.id, "tipe": question.tipe,
                                 **score_retrieval(question, chunks[:k])})
        print(f"potongan {size} huruf, nama produk {'ya' if with_name else 'tidak'}: selesai", flush=True)
    return pd.DataFrame(rows)


def held_out_score(detail: pd.DataFrame, settings: list[str]) -> float:
    """Memilih pengaturan dengan separuh soal, lalu mengukurnya di separuh lain. Diulang dengan pembagian acak.

    Tanpa ini hasilnya terlalu bagus, karena soal yang sama dipakai untuk memilih dan untuk menilai.
    """
    table = detail.pivot(index="id", columns=settings, values="kutipan_ada").to_numpy(dtype=float)
    types = detail.drop_duplicates("id").sort_values("id")["tipe"].to_numpy()
    random = np.random.default_rng(0)
    scores = []
    for _ in range(SPLITS):
        chosen = np.concatenate([random.permutation(np.flatnonzero(types == kind))[:(types == kind).sum() // 2]
                                 for kind in np.unique(types)])
        rest = np.setdiff1d(np.arange(len(types)), chosen)
        scores.append(table[rest, table[chosen].sum(axis=0).argmax()].mean())
    return float(np.mean(scores))


def main() -> None:
    questions = load_questions()
    questions = questions[questions["tipe"] != "tidak_ada_jawaban"]
    detail = evaluate(questions, Embedder())
    settings = ["ukuran_potongan", "nama_produk", "pencarian", "k", "huruf_ke_llm"]
    summary = detail.groupby(settings)[["halaman_benar", "kutipan_ada"]].sum()
    by_type = detail.pivot_table(index=settings, columns="tipe", values="kutipan_ada", aggfunc="sum").add_prefix("kutipan_")
    summary = summary.join(by_type).astype(int).reset_index().sort_values("kutipan_ada", ascending=False)
    config.TABLES_DIR.mkdir(parents=True, exist_ok=True)
    summary.to_csv(config.TABLES_DIR / "retrieval_experiments.csv", index=False)
    print(summary.to_string(index=False))
    print(f"Di soal yang tidak dipakai untuk memilih: {held_out_score(detail, settings):.0%} kalimat bukti lengkap")


if __name__ == "__main__":
    main()
