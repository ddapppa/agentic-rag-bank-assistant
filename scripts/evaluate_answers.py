"""Menguji satu sistem tanya jawab dengan semua soal uji, lalu menilai jawabannya.

Cara pakai (dari folder utama proyek, setelah build_index.py dan mengisi .env):
    python scripts/evaluate_answers.py --sistem agent                   semua soal
    python scripts/evaluate_answers.py --sistem agent --sehari-hari     soal yang sama dalam bahasa sehari-hari
    python scripts/evaluate_answers.py --sistem agent --soal-baru       60 soal lain (N01-N60)
    python scripts/evaluate_answers.py --sistem agent --soal Q01 Q36    soal tertentu, untuk percobaan (tabel tidak disimpan)

Jawaban LLM disimpan di data/processed/llm_cache/. Kalau kuota gratis habis di tengah jalan,
jalankan lagi besok: soal yang sudah dijawab tidak diminta ulang.
Nilai dari program bisa dikoreksi lewat data/eval/answer_reviews.csv, lengkap dengan alasannya.
Hasil: reports/tables/<sistem>.csv dan <sistem>_per_question.csv, dengan akhiran _everyday untuk bahasa sehari-hari
dan _new untuk soal baru
"""

import argparse
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import config  # noqa: E402
from src.answer import Answer  # noqa: E402
from src.llm import CachedClient, GeminiClient, InvalidModelNameError, LLMUnavailableError, MissingApiKeyError  # noqa: E402
from src.metrics import citation_correct, score_retrieval  # noqa: E402
from src.questions import load_questions  # noqa: E402
from src.numeric import unsupported_numbers  # noqa: E402
from src.scoring import matches_key  # noqa: E402
from src.systems import SYSTEMS, load_system, search_version  # noqa: E402


def score_answer(question, answer: Answer) -> dict:
    must_refuse = question.tipe == "tidak_ada_jawaban"
    correct = answer.ditolak if must_refuse else not answer.ditolak and matches_key(answer.jawaban, question.kunci)
    # Soal hitungan memang menghasilkan angka baru, jadi angkanya tidak dianggap dikarang.
    check_numbers = not answer.ditolak and question.tipe != "hitungan"
    # RAG hanya mencari sekali, jadi semua kutipannya berasal dari pencarian pertama.
    first_quotes = answer.konteks[:answer.kutipan_setelah_cari[0]] if answer.kutipan_setelah_cari else answer.konteks
    invented = unsupported_numbers(answer.jawaban, [question.pertanyaan, *(c.teks for c in answer.konteks), *answer.perhitungan])
    return {
        "id": question.id, "tipe": question.tipe, "pertanyaan": question.pertanyaan,
        "jawaban_benar": question.jawaban_benar, "jawaban_sistem": answer.jawaban,
        "ditolak": answer.ditolak, "benar": correct,
        "bukti_lengkap_awal": None if must_refuse else score_retrieval(question, first_quotes)["kutipan_ada"],
        "bukti_lengkap": None if must_refuse else score_retrieval(question, answer.konteks)["kutipan_ada"],
        "sitasi_benar": None if must_refuse else citation_correct(question, answer.sumber),
        "sumber_disebut": "; ".join(f"{doc_id}:{page}" for doc_id, page in answer.sumber),
        "angka_tanpa_dasar": "; ".join(sorted(invented)) if check_numbers else "",
        "alat": "; ".join(answer.alat), "perhitungan": "; ".join(answer.perhitungan), "panggilan_llm": answer.panggilan_llm,
        "token_masuk": answer.token_masuk, "token_keluar": answer.token_keluar, "detik": answer.detik,
    }


def apply_reviews(detail: pd.DataFrame) -> pd.DataFrame:
    """Memakai nilai hasil pembacaan untuk jawaban yang teksnya persis sama dengan yang pernah dibaca."""
    reviews = pd.read_csv(config.ANSWER_REVIEWS_CSV)
    verdicts = {(row.id, row.jawaban_sistem): row.benar for row in reviews.itertuples()}
    reviewed = [verdicts.get((row.id, row.jawaban_sistem)) for row in detail.itertuples()]
    detail = detail.assign(benar_menurut_program=detail["benar"])
    detail["benar"] = [bool(old if new is None else new) for old, new in zip(detail["benar"], reviewed)]
    changed = detail.loc[detail["benar"] != detail["benar_menurut_program"], "id"].tolist()
    print(f"Nilai yang dikoreksi setelah dibaca: {', '.join(changed) or 'tidak ada'}")
    return detail


def summarize(detail: pd.DataFrame, model: str) -> pd.DataFrame:
    answerable = detail[detail["tipe"] != "tidak_ada_jawaban"]
    refusable = detail[detail["tipe"] == "tidak_ada_jawaban"]
    answered = detail[~detail["ditolak"]]
    rows = [("Jawaban benar", answerable["benar"])]
    rows += [(f"Jawaban benar: {tipe}", group["benar"]) for tipe, group in answerable.groupby("tipe")]
    rows += [
        ("Sitasi benar", answerable["sitasi_benar"]),
        ("Berhasil menolak", refusable["ditolak"]),
        ("Penolakan keliru", answerable["ditolak"]),
        ("Jawaban dengan angka tanpa dasar", answered["angka_tanpa_dasar"] != ""),
    ]
    table = pd.DataFrame([{"ukuran": name, "jumlah": int(values.sum()), "dari": len(values),
                           "persen": round(100 * values.mean(), 1) if len(values) else None}
                          for name, values in rows])
    print(f"Model: {model}\n{table.to_string(index=False)}")
    print(f"Waktu jawab: median {detail['detik'].median():.1f} detik, persentil ke-95 {detail['detik'].quantile(0.95):.1f} detik")
    print(f"Panggilan LLM: rata-rata {detail['panggilan_llm'].mean():.1f}, paling banyak {detail['panggilan_llm'].max()}")
    print(f"Token rata-rata: masuk {detail['token_masuk'].mean():.0f}, keluar {detail['token_keluar'].mean():.0f}")
    return table.assign(model=model)


def main(name: str, chosen: list[str] | None, everyday: bool, new: bool) -> None:
    questions = load_questions(everyday, new, layout=search_version(name).layout)
    if chosen:
        questions = questions[questions["id"].isin(chosen)]
    try:
        llm = CachedClient(GeminiClient())
    except (MissingApiKeyError, InvalidModelNameError) as error:
        sys.exit(str(error))
    system = load_system(name, llm)

    rows = []
    for number, question in enumerate(questions.itertuples(), 1):
        try:
            rows.append(score_answer(question, system.answer(question.pertanyaan)))
        except LLMUnavailableError as error:
            sys.exit(f"Berhenti di {question.id} ({number - 1} dari {len(questions)} soal selesai). "
                     f"Kode {error.code}: {error}\n"
                     "Kode 429 berarti kuota habis; jalankan lagi nanti, soal yang selesai tidak diulang.")
        print(f"{number}/{len(questions)} {question.id} {'benar' if rows[-1]['benar'] else 'SALAH'}", flush=True)

    detail = apply_reviews(pd.DataFrame(rows))
    summary = summarize(detail, llm.name)
    if not chosen:
        config.TABLES_DIR.mkdir(parents=True, exist_ok=True)
        table = name + ("_everyday" if everyday else "_new" if new else "")
        summary.to_csv(config.TABLES_DIR / f"{table}.csv", index=False)
        detail.to_csv(config.TABLES_DIR / f"{table}_per_question.csv", index=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--soal", nargs="+", help="hanya menguji soal dengan kode ini, contoh: Q01 Q36")
    parser.add_argument("--sistem", choices=SYSTEMS, required=True, help="sistem yang diuji")
    question_set = parser.add_mutually_exclusive_group()
    question_set.add_argument("--sehari-hari", action="store_true", help="memakai soal versi bahasa sehari-hari")
    question_set.add_argument("--soal-baru", action="store_true", help="memakai 60 soal baru (N01-N60)")
    arguments = parser.parse_args()
    main(arguments.sistem, arguments.soal, arguments.sehari_hari, arguments.soal_baru)
