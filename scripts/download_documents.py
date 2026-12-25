"""Mengunduh semua PDF di data/documents.csv, lalu membaca isinya per halaman.

Cara pakai (dari folder utama proyek):
    python scripts/download_documents.py            # hanya mengunduh yang belum ada
    python scripts/download_documents.py --ulang    # mengunduh ulang semuanya
"""

import argparse
import sys
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import config, documents  # noqa: E402

DOWNLOAD_WORKERS = 6
READ_WORKERS = 4


def load_previous_downloads() -> dict:
    if not config.DOWNLOADS_CSV.exists():
        return {}
    records = pd.read_csv(config.DOWNLOADS_CSV).to_dict("records")
    return {record["doc_id"]: record for record in records if record["status"] == "ok"}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ulang", action="store_true", help="unduh ulang semua dokumen")
    arguments = parser.parse_args()

    table = documents.load_documents()
    previous = {} if arguments.ulang else load_previous_downloads()

    def get_record(row) -> dict:
        if row.doc_id in previous and documents.pdf_path(row.doc_id).exists():
            return previous[row.doc_id]
        return documents.download_document(row.doc_id, row.url)

    # map() menjaga urutan hasil sama dengan urutan di documents.csv
    with ThreadPoolExecutor(DOWNLOAD_WORKERS) as pool:
        records = list(pool.map(get_record, table.itertuples()))

    succeeded = [record for record in records if record["status"] == "ok"]
    with ProcessPoolExecutor(READ_WORKERS) as pool:
        pages_per_document = list(pool.map(documents.read_pages, [r["doc_id"] for r in succeeded]))

    for record, pages in zip(succeeded, pages_per_document):
        record["jumlah_halaman"] = len(pages)
        record["jumlah_huruf"] = sum(len(page["teks"]) for page in pages)

    for record in records:
        print(f"{record['doc_id']:<24} {record['status'][:80]:<12} "
              f"hal={record.get('jumlah_halaman', '-')} huruf={record.get('jumlah_huruf', '-')}")

    pd.DataFrame(records).to_csv(config.DOWNLOADS_CSV, index=False)
    documents.save_pages([page for pages in pages_per_document for page in pages])
    print(f"\n{len(succeeded)} dari {len(records)} dokumen siap dipakai, "
          f"{sum(len(pages) for pages in pages_per_document)} halaman.")


if __name__ == "__main__":
    main()
