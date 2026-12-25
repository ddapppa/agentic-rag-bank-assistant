"""Lembar pemeriksaan soal uji: dibuat dari questions.csv, diisi pemeriksa, lalu hasilnya disimpan kembali.

Cara pakai (dari folder utama proyek):
    python scripts/review_questions.py buat       membuat data/eval/lembar_periksa.xlsx + gambar halamannya
    python scripts/review_questions.py terapkan --oleh "nama pemeriksa"
                                                  memindahkan hasil pemeriksaan ke questions.csv

Nama pemeriksa wajib diisi dan ikut disimpan, supaya jelas soal diperiksa manusia atau AI.
"""

import argparse
import re
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import pdfplumber
from openpyxl import Workbook, load_workbook
from openpyxl.formatting.rule import CellIsRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.worksheet.datavalidation import DataValidation

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import config  # noqa: E402
from src.documents import load_documents, pdf_path  # noqa: E402
from src.questions import load_questions, parse_quotes, parse_sources, quote_boxes  # noqa: E402

REVIEW_XLSX = config.EVAL_DIR / "lembar_periksa.xlsx"
EVIDENCE_DIR = config.PROCESSED_DIR / "bukti"
WORKERS = 4
IMAGE_DPI = 130

VERDICTS = ["Benar", "Salah", "Ragu"]
TYPE_LABELS = {"fakta": "Fakta", "perbandingan": "Perbandingan", "hitungan": "Hitungan",
               "tidak_ada_jawaban": "Harus ditolak"}
HEADERS = ["No", "Jenis", "Pertanyaan", "Jawaban yang disusun", "Bukti 1", "Bukti 2", "Bukti 3",
           "Kutipan di PDF", "Catatan", "Hasil cek", "Perbaikan / komentar"]
WIDTHS = [6, 14, 44, 44, 25, 25, 25, 42, 36, 12, 40]
VERDICT_COLUMN, COMMENT_COLUMN = HEADERS.index("Hasil cek") + 1, HEADERS.index("Perbaikan / komentar") + 1

FONT = "Arial"
HEADER_FILL = PatternFill("solid", fgColor="1F3864")
INPUT_FILL = PatternFill("solid", fgColor="FFF9DB")
LINE = Side(style="thin", color="D0D0D0")
BORDER = Border(left=LINE, right=LINE, top=LINE, bottom=LINE)


def save_evidence_image(task: tuple[str, str, int, list[str]]) -> tuple[str, str, int, int]:
    """Menyimpan gambar halaman dengan kutipan yang distabilo. Mengembalikan jumlah kutipan yang ditemukan."""
    question_id, doc_id, page_number, quotes = task
    with pdfplumber.open(pdf_path(doc_id)) as pdf:
        page = pdf.pages[page_number - 1]
        found = [boxes for boxes in (quote_boxes(page, quote) for quote in quotes) if boxes]
        image = page.to_image(resolution=IMAGE_DPI)
        for boxes in found:
            image.draw_rects(boxes, fill=(255, 221, 0, 90), stroke=(230, 120, 0), stroke_width=2)
        image.save(evidence_path(question_id, doc_id, page_number), quantize=False)
    return question_id, doc_id, page_number, len(found)


def evidence_path(question_id: str, doc_id: str, page_number: int) -> Path:
    return EVIDENCE_DIR / f"{question_id}_{doc_id}_h{page_number}.png"


def evidence_links(question, doc_ids: list[str]) -> list[tuple[str, str]]:
    """Pasangan (tulisan, alamat relatif). Soal yang harus ditolak ditautkan ke PDF yang perlu dicek."""
    sources = parse_sources(question.sumber)
    if sources:
        return [(f"{doc_id} hal. {page}", f"../processed/bukti/{evidence_path(question.id, doc_id, page).name}")
                for doc_id, page in sources]
    mentioned = [doc_id for doc_id in doc_ids if re.search(rf"\b{re.escape(doc_id)}\b", question.catatan)]
    return [(f"{doc_id} (PDF)", f"../raw/{doc_id}.pdf") for doc_id in mentioned]


def note_text(question) -> str:
    other = question.sumber_lain.replace(":", " hal. ")
    return " ".join(filter(None, [question.catatan, other and f"Halaman lain yang juga benar: {other}."]))


def style(cell, *, bold=False, color="000000", size=10, fill=None, center=False, border=True) -> None:
    cell.font = Font(name=FONT, bold=bold, color=color, size=size)
    cell.alignment = Alignment(wrap_text=True, vertical="center" if center else "top",
                               horizontal="center" if center else "left")
    if fill:
        cell.fill = fill
    if border:
        cell.border = BORDER


def write_guide(sheet, total: int) -> None:
    sheet.column_dimensions["A"].width = 26
    sheet.column_dimensions["B"].width = 96
    last_row = total + 1
    answers = f"Periksa!$J$2:$J${last_row}"
    rows = [
        ("Lembar pemeriksaan soal uji", None),
        ("Yang diisi", "Hanya dua kolom kuning di sheet Periksa: Hasil cek dan Perbaikan / komentar."),
        ("Langkah 1", "Baca pertanyaan dan jawaban yang disusun."),
        ("Langkah 2", "Klik Bukti 1 (juga Bukti 2 dan 3 kalau ada). Gambar halaman PDF terbuka, kutipannya distabilo kuning."),
        ("Langkah 3", "Pilih Benar, Salah, atau Ragu. Kalau Salah atau Ragu, tulis alasannya di kolom sebelahnya."),
        ("Soal 'Harus ditolak'", "Jawabannya memang tidak ada di dokumen. Kalau ada tautan PDF, buka dan cari dengan Ctrl+F. "
                                 "Pilih Benar kalau jawabannya memang tidak ketemu."),
        ("Halaman dua kolom", "Pada sebagian PDF, stabilo ikut mengenai kolom di sebelahnya. Yang dinilai isi jawabannya."),
        ("Contoh pengisian", "Hasil cek: Salah   |   Perbaikan / komentar: di PDF tertulis Rp16.000, bukan Rp17.000"),
        ("Kalau selesai", "Simpan file ini (Ctrl+S), tutup Excel, lalu beri tahu Claude."),
        ("Kemajuan", None),
        ("Jumlah soal", f"=COUNTA(Periksa!$A$2:$A${last_row})"),
        *[(verdict, f'=COUNTIF({answers},"{verdict}")') for verdict in VERDICTS],
        ("Belum diperiksa", f"=B11-SUM(B12:B{11 + len(VERDICTS)})"),
    ]
    for number, (label, value) in enumerate(rows, 1):
        heading = value is None
        sheet.cell(number, 1, label)
        style(sheet.cell(number, 1), bold=True, size=14 if number == 1 else 10, border=not heading,
              color="1F3864" if heading else "000000")
        if heading:  # judul dibiarkan melebar ke kolom sebelah, tidak dipotong ke baris baru
            sheet.cell(number, 1).alignment = Alignment(vertical="center")
        if not heading:
            sheet.cell(number, 2, value)
            style(sheet.cell(number, 2))
            sheet.cell(number, 2).number_format = "0"


def write_questions(sheet, questions, doc_ids: list[str]) -> None:
    for column, (header, width) in enumerate(zip(HEADERS, WIDTHS), 1):
        style(sheet.cell(1, column, header), bold=True, color="FFFFFF", fill=HEADER_FILL, center=True)
        sheet.column_dimensions[sheet.cell(1, column).column_letter].width = width
    for row, question in enumerate(questions.itertuples(), 2):
        links = evidence_links(question, doc_ids)
        texts = [text for text, _ in links] + [""] * (3 - len(links))
        values = [question.id, TYPE_LABELS[question.tipe], question.pertanyaan, question.jawaban_benar, *texts,
                  "\n".join(parse_quotes(question.bukti)), note_text(question), None, None]
        for column, value in enumerate(values, 1):
            cell = sheet.cell(row, column, value or None)
            style(cell, fill=INPUT_FILL if column >= VERDICT_COLUMN else None, center=column == VERDICT_COLUMN)
        for column, (_, target) in enumerate(links, HEADERS.index("Bukti 1") + 1):
            sheet.cell(row, column).hyperlink = target
            sheet.cell(row, column).font = Font(name=FONT, size=10, color="0563C1", underline="single")
    last_row = len(questions) + 1
    answers = f"J2:J{last_row}"
    choices = DataValidation(type="list", formula1=f'"{",".join(VERDICTS)}"', allow_blank=True, showErrorMessage=True,
                             errorTitle="Pilihan tidak dikenal", error="Pilih Benar, Salah, atau Ragu.")
    choices.add(answers)
    sheet.add_data_validation(choices)
    for verdict, color in zip(VERDICTS, ["C6EFCE", "FFC7CE", "FFD966"]):
        sheet.conditional_formatting.add(
            answers, CellIsRule(operator="equal", formula=[f'"{verdict}"'], fill=PatternFill("solid", bgColor=color)))
    sheet.freeze_panes = "D2"
    sheet.auto_filter.ref = f"A1:K{last_row}"


def read_review() -> dict[str, tuple[str, str]]:
    """Isi kolom kuning: {nomor soal: (hasil cek, komentar)}."""
    sheet = load_workbook(REVIEW_XLSX)["Periksa"]
    return {row[0]: ((row[VERDICT_COLUMN - 1] or "").strip(), str(row[COMMENT_COLUMN - 1] or "").strip())
            for row in sheet.iter_rows(min_row=2, values_only=True) if row[0]}


def make_review() -> None:
    if REVIEW_XLSX.exists() and any(verdict or comment for verdict, comment in read_review().values()):
        raise SystemExit(f"Berhenti: {REVIEW_XLSX.name} sudah berisi hasil pemeriksaan. Pindahkan dulu filenya.")
    questions = load_questions()
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    tasks = [(q.id, doc_id, page, parse_quotes(q.bukti))
             for q in questions.itertuples() for doc_id, page in parse_sources(q.sumber)]
    with ProcessPoolExecutor(WORKERS) as pool:
        results = list(pool.map(save_evidence_image, tasks))
    missing = [f"{qid} {doc_id} hal. {page}" for qid, doc_id, page, found in results if found == 0]

    workbook = Workbook()
    write_guide(workbook.active, len(questions))
    workbook.active.title = "Petunjuk"
    write_questions(workbook.create_sheet("Periksa"), questions, load_documents()["doc_id"].tolist())
    workbook.calculation.fullCalcOnLoad = True
    workbook.save(REVIEW_XLSX)
    print(f"{len(questions)} soal, {len(tasks)} gambar bukti, tersimpan di {REVIEW_XLSX.relative_to(config.ROOT_DIR)}")
    print("Halaman yang kutipannya tidak bisa distabilo:", missing or "tidak ada")


def apply_review(reviewer: str) -> None:
    questions, review = load_questions(), read_review()
    questions["status_cek"] = [review[qid][0].lower() or "belum" for qid in questions["id"]]
    questions["diperiksa_oleh"] = [reviewer if review[qid][0] else "" for qid in questions["id"]]
    questions["komentar_cek"] = [review[qid][1] for qid in questions["id"]]
    questions.to_csv(config.QUESTIONS_CSV, index=False, encoding="utf-8")
    print(questions["status_cek"].value_counts().to_string())
    for q in questions[questions["status_cek"].isin(["salah", "ragu"])].itertuples():
        print(f"{q.id} ({q.status_cek}): {q.pertanyaan}\n    komentar: {q.komentar_cek or '-'}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("perintah", choices=["buat", "terapkan"])
    parser.add_argument("--oleh", help='nama pemeriksa, wajib untuk "terapkan"')
    arguments = parser.parse_args()
    if arguments.perintah == "buat":
        make_review()
    elif arguments.oleh:
        apply_review(arguments.oleh)
    else:
        parser.error('tulis nama pemeriksanya, contoh: terapkan --oleh "Budi"')
