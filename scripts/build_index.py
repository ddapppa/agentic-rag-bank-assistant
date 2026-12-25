"""Memotong dokumen dan membuat indeks pencarian di data/processed/index/<versi>/.

Cara pakai (dari folder utama proyek, setelah download_documents.py):
    python scripts/build_index.py                    semua versi
    python scripts/build_index.py --versi improved   satu versi
"""

import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import config  # noqa: E402
from src.retrieval import Embedder, build_index, index_folder  # noqa: E402


def main(names: list[str]) -> None:
    embedder = Embedder()
    limit = embedder.model.max_seq_length
    for name in names:
        version = config.VERSIONS[name]
        start = time.perf_counter()
        index = build_index(version, embedder)
        index.save(index_folder(version))
        lengths = [len(embedder.model.tokenizer.encode(f"passage: {chunk.teks_cari}")) for chunk in index.chunks]
        print(f"{name}: {len(index.chunks)} potongan dalam {time.perf_counter() - start:.0f} detik, "
              f"terpanjang {max(lengths)} dari batas {limit} token")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--versi", choices=config.VERSIONS, help="kosongkan untuk membuat semua versi")
    chosen = parser.parse_args().versi
    main([chosen] if chosen else [name for name, version in config.VERSIONS.items() if not version.index_from])
