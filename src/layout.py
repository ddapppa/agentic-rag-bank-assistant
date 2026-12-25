"""Menyusun teks halaman PDF menurut letaknya, supaya sel tabel dan kolom tidak tercampur.

Pembaca PDF biasa menulis semua kata yang sejajar dalam satu baris, walaupun kata-kata itu milik kolom yang berbeda.
Di sini tabel bergaris ditulis per baris tabel ("Biaya Administrasi per Bulan | Rp.5.000"), dan teks berkolom dibaca
satu kolom sampai selesai, baru kolom berikutnya.

Masukannya hanya kotak: kata, tabel, dan pita warna. Yang mengambilnya dari PDF adalah src/documents.py.
"""

import re
from dataclasses import dataclass, replace
from statistics import median, median_low

# Dalam satuan tinggi huruf
COLUMN_GAP = 1.2        # ruang kosong mendatar yang bisa berarti pemisah kolom
ROW_TOLERANCE = 0.5     # selisih letak kata yang masih dianggap satu baris
LABEL_SPACING = 1.8     # jarak terjauh antarbaris di dalam satu label
TABLE_PADDING = 0.5     # jarak garis tabel ke tulisannya
BAND_HEIGHT = 5         # kotak berwarna yang lebih tinggi dari ini dianggap latar, bukan pita judul

BAND_WIDTH = 0.8        # pita judul selebar ini atau lebih, dibanding lebar teks halaman
COLUMN_LINES = 4        # kolom teks paling sedikit punya baris sebanyak ini
SENTENCE_WORDS = 5      # rata-rata kata per baris pada kalimat; di bawah ini kemungkinan label atau nilai
ROW_LENGTH = 300        # baris tabel yang lebih panjang dari ini (dalam huruf) ditulis per sel
LABEL_LENGTH = 80       # sel yang lebih pendek dari ini (dalam huruf) dianggap label

LIST_MARK = re.compile(r"^(\(?\w{1,3}[.)]|[^\w\s]{1,2}|\d{1,2})$")      # "1.", "a)", "•", "12"


@dataclass(frozen=True, eq=False)
class Box:
    """Kotak di halaman: satu kata (text terisi), satu tabel bergaris (rows terisi), atau satu sel."""

    x0: float
    x1: float
    top: float
    bottom: float
    text: str = ""
    rows: tuple[tuple["Box", ...], ...] = ()

    @property
    def middle(self) -> float:
        return (self.top + self.bottom) / 2

    @property
    def height(self) -> float:
        return self.bottom - self.top

    @property
    def area(self) -> float:
        return (self.x1 - self.x0) * self.height

    def holds(self, word: "Box") -> bool:
        return self.x0 <= (word.x0 + word.x1) / 2 <= self.x1 and self.top <= word.middle <= self.bottom

    def is_inside(self, other: "Box") -> bool:
        return (self is not other and other.x0 - 1 <= self.x0 and self.x1 <= other.x1 + 1
                and other.top - 1 <= self.top and self.bottom <= other.bottom + 1 and self.area < other.area)

    def cells(self) -> list["Box"]:
        return [cell for row in self.rows for cell in row]


@dataclass(frozen=True)
class Gutter:
    """Ruang kosong tegak di antara dua kolom, dari baris first sampai last."""

    x0: float
    x1: float
    first: int
    last: int


Line = list[Box]
SEPARATOR = Box(0, 0, 0, 0, "|")


def arrange_text(words: list[Box], tables: list[Box] = (), bands: list[Box] = ()) -> str:
    """Teks satu halaman. Garis tegak (|) memisahkan sel tabel atau label dan nilainya."""
    return "\n".join(" ".join(box.text for box in line) for line in PageLayout(words, tables, bands).lines())


class PageLayout:
    """Halaman, atau isi satu sel tabel, yang akan dibaca baris demi baris."""

    def __init__(self, words: list[Box], tables: list[Box], bands: list[Box] = ()):
        self.words = words
        height = median(word.height for word in words) if words else 0
        text_width = max(word.x1 for word in words) - min(word.x0 for word in words) if words else 0
        filled = [table for table in tables if any(cell.holds(word) for cell in table.cells() for word in words)]
        self.tables = [_trim(table, TABLE_PADDING * height) for table in filled]
        self.min_gap = COLUMN_GAP * height
        self.bands = [band for band in bands
                      if band.x1 - band.x0 >= BAND_WIDTH * text_width and band.height <= BAND_HEIGHT * height]

    def lines(self) -> list[Line]:
        outer = [table for table in self.tables if not any(table.is_inside(other) for other in self.tables)]
        in_tables = {word for table in outer for cell in table.cells() for word in self.words if cell.holds(word)}
        return self._region_lines([word for word in self.words if word not in in_tables] + outer)

    def _region_lines(self, items: list[Box]) -> list[Line]:
        """Membelah daerah di ruang kosong antarkolom, lalu membaca tiap bagian: atas, kiri, kanan, bawah."""
        rows = group_rows(items)
        gutter = self._find_columns(rows)
        if gutter is None:
            return self._plain_lines(rows)
        beside = [box for row in rows[gutter.first:gutter.last + 1] for box in row]
        parts = [[box for row in rows[:gutter.first] for box in row],
                 [box for box in beside if box.x1 <= gutter.x0 + 1], [box for box in beside if box.x0 >= gutter.x1 - 1],
                 [box for row in rows[gutter.last + 1:] for box in row]]
        lines, done = [], set()
        for part in parts:
            new = [box for box in dict.fromkeys(part) if box not in done]       # tabel ada di setiap baris yang dilewatinya
            done.update(new)
            lines += self._region_lines(new) if new else []
        return lines

    def _find_columns(self, rows: list[Line]) -> Gutter | None:
        """Pemisah kolom teks yang paling panjang, atau None kalau daerah ini tidak berkolom."""
        gutters = {self._extend(rows, number, gap) for number, row in enumerate(rows) for gap in self._gaps(row)
                   if self._free(row, *gap)}
        candidates = []
        for gutter in gutters:
            left, right, aligned = _sides(rows, gutter)
            if _are_columns(left, right, aligned):
                candidates.append((min(len(left), len(right)), gutter.x1 - gutter.x0, -gutter.x0, gutter))
        return max(candidates, key=lambda candidate: candidate[:3])[3] if candidates else None

    def _gaps(self, row: Line) -> list[tuple[float, float]]:
        gaps, right = [], row[0].x1
        for box in row[1:]:
            if box.x0 - right >= self.min_gap:
                gaps.append((right, box.x0))
            right = max(right, box.x1)
        return gaps

    def _extend(self, rows: list[Line], start: int, gap: tuple[float, float]) -> Gutter:
        """Memperpanjang ruang kosong ke atas dan ke bawah selama tidak ada kata yang menutupnya."""
        ends = []
        for step in (-1, 1):
            position = start
            while 0 <= position + step < len(rows) and (free := self._free(rows[position + step], *gap)):
                gap = free
                position += step
            ends.append(position)
        return Gutter(*gap, *ends)

    def _free(self, row: Line, x0: float, x1: float) -> tuple[float, float] | None:
        """Bagian x0 sampai x1 yang tetap kosong di baris ini, atau None kalau tertutup."""
        if any(band.top <= box.middle <= band.bottom for band in self.bands for box in row if not box.rows):
            return None
        centre = (x0 + x1) / 2
        x0 = max([x0, *(box.x1 for box in row if (box.x0 + box.x1) / 2 <= centre)])
        x1 = min([x1, *(box.x0 for box in row if (box.x0 + box.x1) / 2 > centre)])
        return (x0, x1) if x1 - x0 >= self.min_gap else None

    def _plain_lines(self, rows: list[Line]) -> list[Line]:
        lines, done = [], set()
        for number, row in enumerate(rows):
            for table in row:
                if table.rows and table not in done:
                    done.add(table)
                    lines += self._table_lines(table)
            words = [box for box in row if not box.rows]
            lines += [self._mark_columns(rows, number, words)] if words else []
        return lines

    def _mark_columns(self, rows: list[Line], number: int, words: Line) -> Line:
        """Menulis garis tegak di ruang kosong yang juga ada di baris sebelah, misalnya di antara label dan nilai."""
        gaps = [after.x0 - before.x1 for before, after in zip(words, words[1:])]
        usual = median_low(gaps) if len(gaps) >= 3 else 0
        line = words[:1]
        for before, after, gap in zip(words, words[1:], gaps):
            # Pada teks rata kanan-kiri semua spasinya lebar, jadi ruang kosong harus menonjol atau bersebelahan dengan angka.
            stands_out = gap >= 2 * usual or any(char.isdigit() for char in before.text + after.text)
            if gap >= self.min_gap and stands_out and not LIST_MARK.match(before.text):
                aligned = _sides(rows, self._extend(rows, number, (before.x1, after.x0)))[2]
                line += [SEPARATOR] if aligned >= 2 else []
            line.append(after)
        return line

    def _table_lines(self, table: Box) -> list[Line]:
        contents = self._cell_contents(table)
        tops = [min(cell.top for cell in row) for row in table.rows]
        ends = [*tops[1:], max(cell.bottom for cell in contents)]
        lines = []
        for row, top, end in zip(table.rows, tops, ends):
            parts = []
            for cell in sorted(contents, key=lambda cell: cell.x0):
                content = contents[cell]
                if cell.top >= end - 2 or cell.bottom <= top + 2 or not content:
                    continue        # sel ini tidak berada di baris tabel yang sedang ditulis
                reaches_further = cell not in row or cell.bottom > end + 2
                if reaches_further and not _is_label(content):      # sel tinggi yang panjang: hanya baris yang sejajar
                    content = [line for line in content if top <= line[0].middle < end]
                parts += [content] if content else []       # label yang tinggi ("Per hari") ditulis lagi di tiap baris
            lines += _row_lines(parts)
        return lines

    def _cell_contents(self, table: Box) -> dict[Box, list[Line]]:
        cells = table.cells()
        words: dict[Box, list[Box]] = {cell: [] for cell in cells}
        for word in self.words:
            holders = [cell for cell in cells if cell.holds(word)]
            if holders:     # kotak kecil di dalam sel dibaca sebagai isi sel itu
                words[max(holders, key=lambda cell: cell.area)].append(word)
        nested = [other for other in self.tables if other.is_inside(table)]
        return {cell: PageLayout(words[cell], [other for other in nested if other.is_inside(cell)]).lines() for cell in cells}


def group_rows(items: list[Box]) -> list[Line]:
    """Mengelompokkan kata yang sejajar. Tabel ikut di setiap baris yang dilewatinya, sebagai penghalang."""
    rows: list[Line] = []
    for word in sorted((item for item in items if not item.rows), key=lambda box: box.middle):
        if rows and word.middle - rows[-1][0].middle <= ROW_TOLERANCE * word.height:
            rows[-1].append(word)
        else:
            rows.append([word])
    for table in (item for item in items if item.rows):
        crossed = [row for row in rows if table.top <= row[0].middle <= table.bottom]
        for row in crossed:
            row.append(table)
        if not crossed:
            rows.append([table])
    rows.sort(key=lambda row: row[0].top if row[0].rows else row[0].middle)
    return [sorted(row, key=lambda box: box.x0) for row in rows]


def _trim(table: Box, padding: float) -> Box:
    """Garis tabel lebih lebar dari tulisannya. Tanpa ini, celah di antara dua tabel yang berdampingan terlihat terlalu sempit."""
    return replace(table, x0=table.x0 + padding, x1=table.x1 - padding)


def _sides(rows: list[Line], gutter: Gutter) -> tuple[list[Line], list[Line], int]:
    """Baris di kiri dan di kanan ruang kosong, dan jumlah baris yang kedua sisinya berisi kata."""
    left, right, aligned = [], [], 0
    for row in rows[gutter.first:gutter.last + 1]:
        before = [box for box in row if box.x1 <= gutter.x0 + 1]
        after = [box for box in row if box.x0 >= gutter.x1 - 1]
        left += [before] if before else []
        right += [after] if after else []
        aligned += all(any(not box.rows for box in side) for side in (before, after))
    return left, right, aligned


def _are_columns(left: list[Line], right: list[Line], aligned: int) -> bool:
    """Membedakan dua kolom teks dari pasangan label dan nilai, yang barisnya selalu sejajar."""
    has_table = [any(box.rows for line in side for box in line) for side in (left, right)]
    if any(len(side) < COLUMN_LINES and not table for side, table in zip((left, right), has_table)):
        return False
    if any(has_table):
        return True
    short = [sum(map(len, side)) / len(side) < SENTENCE_WORDS for side in (left, right)]
    share_aligned = aligned / min(len(left), len(right))
    return not any(short) or share_aligned < (0.3 if short[0] else 0.6)


def _is_label(content: list[Line]) -> bool:
    """Teks pendek yang barisnya rapat. Kalau barisnya berjauhan, isinya beberapa label."""
    middles = [line[0].middle for line in content]
    spacing = LABEL_SPACING * content[0][0].height
    return _length(content) <= LABEL_LENGTH and all(below - above <= spacing for above, below in zip(middles, middles[1:]))


def _is_list(content: list[Line]) -> bool:
    """Sel yang tiap barisnya berdiri sendiri: nilai yang diawali titik dua, atau deretan nomor."""
    separate = sum(line[0].text.startswith(":") or (len(line) == 1 and bool(LIST_MARK.match(line[0].text))) for line in content)
    return separate >= max(2, len(content) / 2)


def _row_lines(cells: list[list[Line]]) -> list[Line]:
    """Menulis satu baris tabel dari isi sel-selnya, dari kiri ke kanan."""
    if len(cells) < 2:
        return cells[0] if cells else []
    if any(_is_list(cell) for cell in cells):
        return _side_by_side(cells)
    whole = [[box for line in cell for box in line] for cell in cells]
    if sum(map(_length, cells)) <= ROW_LENGTH:
        return [_with_separators(whole)]
    if _length(cells[0]) <= LABEL_LENGTH:       # label pendek dengan penjelasan panjang
        return [_with_separators([whole[0], cells[1][0]]), *cells[1][1:], *(line for cell in cells[2:] for line in cell)]
    return [line for cell in cells for line in cell]


def _side_by_side(cells: list[list[Line]]) -> list[Line]:
    """Menulis baris yang sejajar dari beberapa sel dalam satu baris."""
    rows: list[list[Line]] = []
    for line in sorted((line for cell in cells for line in cell), key=lambda line: line[0].middle):
        if rows and line[0].middle - rows[-1][0][0].middle <= ROW_TOLERANCE * line[0].height:
            rows[-1].append(line)
        else:
            rows.append([line])
    return [_with_separators(sorted(row, key=lambda line: line[0].x0)) for row in rows]


def _with_separators(parts: list[Line]) -> Line:
    line = list(parts[0])
    for part in parts[1:]:
        only_number = len(line) == 1 and LIST_MARK.match(line[0].text)
        line += part if only_number else [SEPARATOR, *part]
    return line


def _length(content: list[Line]) -> int:
    return sum(len(box.text) + 1 for line in content for box in line)
