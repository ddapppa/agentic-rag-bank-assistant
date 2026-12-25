"""Penyusunan teks halaman menurut letaknya, diuji dengan kotak buatan (tanpa PDF)."""

from src.layout import Box, arrange_text

LETTER, SPACE, HEIGHT = 5, 3, 10


def text_line(text: str, x: float, top: float) -> list[Box]:
    """Kata-kata satu baris yang dimulai di x."""
    boxes = []
    for word in text.split():
        boxes.append(Box(x, x + LETTER * len(word), top, top + HEIGHT, word))
        x = boxes[-1].x1 + SPACE
    return boxes


def page(*lines: tuple[str, float, float]) -> list[Box]:
    return [word for line in lines for word in text_line(*line)]


def grid(*rows: list[tuple[float, float, float, float]]) -> Box:
    """Tabel dari sel (x0, x1, atas, bawah), dikelompokkan per baris seperti hasil pdfplumber."""
    cells = tuple(tuple(Box(*cell) for cell in row) for row in rows)
    flat = [cell for row in cells for cell in row]
    return Box(min(cell.x0 for cell in flat), max(cell.x1 for cell in flat),
               min(cell.top for cell in flat), max(cell.bottom for cell in flat), rows=cells)


def test_wrapped_label_stays_with_its_value():
    words = page(("Biaya Administrasi", 5, 5), ("per Bulan", 5, 17), ("Rp5.000", 125, 5),
                 ("Administrasi Bulanan", 205, 5), ("Kartu", 205, 17), ("Rp0", 325, 5))
    table = grid([(0, 120, 0, 30), (120, 200, 0, 30), (200, 320, 0, 30), (320, 360, 0, 30)])
    assert arrange_text(words, [table]) == "Biaya Administrasi per Bulan | Rp5.000 | Administrasi Bulanan Kartu | Rp0"


def test_short_tall_cell_is_repeated_on_every_row_it_covers():
    words = page(("Kamar", 5, 5), ("200.000", 205, 5), ("Per hari", 105, 20), ("ICU", 5, 35), ("500.000", 205, 35))
    table = grid([(0, 100, 0, 30), (100, 200, 0, 60), (200, 260, 0, 30)], [(0, 100, 30, 60), (200, 260, 30, 60)])
    assert arrange_text(words, [table]) == "Kamar | Per hari | 200.000\nICU | Per hari | 500.000"


def test_tall_cell_with_several_labels_follows_the_height_of_the_values():
    words = page(("a. Tenor sampai 10 tahun", 5, 5), ("1,00%", 205, 5),
                 ("b. Tenor lebih dari 10 tahun", 5, 45), ("1,50%", 205, 45))
    table = grid([(0, 200, 0, 80), (200, 260, 0, 40)], [(200, 260, 40, 80)])
    assert arrange_text(words, [table]) == "a. Tenor sampai 10 tahun | 1,00%\nb. Tenor lebih dari 10 tahun | 1,50%"


def test_values_starting_with_a_colon_stay_on_their_own_line():
    words = page(("Nama Produk", 5, 5), ("Mata Uang", 5, 17), (": Tabungan", 105, 5), (": Rupiah", 105, 17))
    table = grid([(0, 100, 0, 30), (100, 200, 0, 30)])
    assert arrange_text(words, [table]) == "Nama Produk | : Tabungan\nMata Uang | : Rupiah"


def test_labels_and_values_without_borders_are_read_row_by_row():
    words = page(("Setoran Awal", 0, 0), ("Rp500.000", 150, 0), ("Saldo Minimum", 0, 15), ("Rp50.000", 150, 15),
                 ("Biaya Penalti", 0, 30), ("Rp5.000", 150, 30), ("Penutupan Rekening", 0, 45), ("Rp50.000", 150, 45))
    assert arrange_text(words).split("\n") == ["Setoran Awal | Rp500.000", "Saldo Minimum | Rp50.000",
                                              "Biaya Penalti | Rp5.000", "Penutupan Rekening | Rp50.000"]


def column(name: str, x: float, top: float) -> list[tuple[str, float, float]]:
    return [(f"{name}{number} a b c d e", x, top + 15 * number) for number in range(4)]


def read_order(text: str) -> list[str]:
    return [line.split()[0] for line in text.split("\n")]


def test_text_columns_are_read_one_after_the_other():
    words = page(("judul halaman yang melintasi kedua kolom di bawahnya ini", 0, 0),
                 *column("kiri", 0, 20), *column("kanan", 150, 20))
    left, right = [f"kiri{number}" for number in range(4)], [f"kanan{number}" for number in range(4)]
    assert read_order(arrange_text(words)) == ["judul", *left, *right]


def test_colored_heading_band_separates_the_sections():
    words = page(*column("satu", 0, 0), *column("dua", 150, 0), ("BIAYA", 0, 65),
                 *column("tiga", 0, 80), *column("empat", 150, 80))
    first, second, third, fourth = ([f"{name}{number}" for number in range(4)] for name in ("satu", "dua", "tiga", "empat"))
    heading = Box(0, 210, 62, 78)
    assert read_order(arrange_text(words, bands=[heading])) == [*first, *second, "BIAYA", *third, *fourth]


def test_words_outside_every_cell_are_not_lost():
    words = page(("Label", 5, 5), ("Nilai", 105, 5), ("catatan di luar tabel", 0, 40))
    table = grid([(0, 100, 0, 20), (100, 200, 0, 20)])
    assert arrange_text(words, [table]) == "Label | Nilai\ncatatan di luar tabel"
