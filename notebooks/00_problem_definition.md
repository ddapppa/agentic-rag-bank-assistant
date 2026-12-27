# 00. Rumusan Masalah

## Masalah
Nasabah sering bertanya hal yang jawabannya sudah tertulis di dokumen resmi: berapa biaya
administrasinya, berapa lama masa tunggunya, apa yang tidak ditanggung. Dokumennya panjang, dan
chatbot umum bisa menjawab dengan yakin padahal angkanya salah. Untuk produk keuangan, jawaban
yang salah tetapi meyakinkan lebih berbahaya daripada "saya tidak tahu".

## Tujuan
Membuat asisten yang menjawab **hanya dari dokumen resmi**, selalu menyebut dokumen dan halamannya,
dan **menolak** kalau jawabannya tidak ada di dokumen. Ketepatannya diukur, bukan dikira-kira.

## Istilah
| Istilah | Arti |
|---|---|
| RIPLAY | Ringkasan Informasi Produk dan Layanan, dokumen ringkas resmi tiap produk bank/asuransi |
| LLM | Model bahasa yang menyusun jawaban, di proyek ini Gemini (bisa diganti) |
| RAG | Cari dulu potongan dokumen yang cocok, lalu LLM menjawab dari potongan itu |
| Agen | LLM yang memilih sendiri alat yang dipakai: cari dokumen, bandingkan produk, hitung, atau tolak |
| Halusinasi | Jawaban yang tidak didukung isi dokumen |

## Pertanyaan yang ingin dijawab
1. Berapa persen jawaban yang benar dan didukung halaman yang disebut?
2. Apakah agen lebih baik daripada RAG biasa, atau hanya lebih lambat?
3. Berapa sering sistem mengarang, dan berapa sering ia berhasil menolak?
4. Berapa lama waktu jawabnya?

## Data
- **24 dokumen RIPLAY, 142 halaman**: 10 produk bank, 14 produk asuransi. Daftarnya di
  `data/documents.csv`, tanggal unduh dan sidik jari file di `data/downloads.csv`.
- PDF tidak ikut di repo karena hak ciptanya milik penerbit. `scripts/download_documents.py`
  mengunduhnya langsung dari situs resmi.
- Tidak ada data nasabah maupun dokumen internal.

## Soal uji
Soal disusun **sebelum** sistemnya dibuat, supaya soal tidak menyesuaikan kemampuan sistem.

| Jenis | Jumlah | Yang diuji |
|---|---:|---|
| Fakta | 31 | satu angka atau aturan dari satu dokumen; semua 24 dokumen punya soal |
| Perbandingan | 10 | menggabungkan dua atau tiga produk |
| Hitungan | 7 | memakai angka dokumen untuk menghitung |
| Harus ditolak | 12 | jawabannya tidak ada di dokumen, atau meminta nasihat |

Tiap soal menyimpan jawaban benar, halaman sumber, dan kutipan pendukung (`data/eval/questions.csv`).

Karena disusun sambil membaca dokumennya, kata-kata soal ini mirip isi dokumen. Untuk memeriksa apakah
sistem juga paham bahasa sehari-hari, semua soal ditulis ulang di `data/eval/questions_everyday.csv`
dengan jawaban dan bukti yang sama. Versi ini dibuat belakangan, tetapi selesai sebelum diukur.

**Soal baru.** Soal lama ikut dipakai untuk memilih pengaturan pencarian. Karena itu dibuat 60 soal lain dalam bahasa
sehari-hari (`data/eval/questions_new.csv`, kode N01 sampai N60): 38 fakta, 12 perbandingan, dan 10 yang harus ditolak.
Soal ini dikunci sebelum pencarian yang baru diukur dan tidak dipakai untuk memilih pengaturan apa pun.

Versi nomor 7 dan 8 di bawah memakai teks halaman yang disusun ulang, jadi 13 kutipan bukti disesuaikan di
`data/eval/evidence_layout.csv`. Fakta dan kunci jawabannya tidak berubah.

Semua soal disusun dan diperiksa ulang oleh AI (Claude) dengan membaca halaman PDF-nya, **belum diperiksa
manusia**. Hasil, nama pemeriksa, dan catatannya ada di kolom `status_cek`, `diperiksa_oleh`, dan
`komentar_cek`. Karena pembuat dan pemeriksanya sama, kesalahan yang sama bisa lolos dua kali.

## Ukuran keberhasilan
| Ukuran | Cara menghitung |
|---|---|
| Jawaban benar | memuat semua angka dan kata di kolom `kunci`, tidak menolak, tidak mengaku sebagian informasinya tidak ditemukan, dan tidak memuat pernyataan yang salah saat dibaca |
| Sitasi benar | semua dokumen yang diperlukan disebut, dan tidak ada halaman di luar kolom `sumber` atau `sumber_lain` |
| Halusinasi | jawaban memuat angka yang tidak ada di potongan dokumen (kecuali soal hitungan). Kalimat yang salah tanpa angka baru tidak tertangkap |
| Keberhasilan menolak | 12 soal harus ditolak yang benar-benar ditolak |
| Penolakan keliru | soal yang ada jawabannya tetapi malah ditolak |
| Waktu jawab | median dan persentil ke-95, dalam detik |

Penilaiannya memakai program, bukan LLM, supaya hasilnya sama kalau diulang. Kelemahannya: angka yang
tertukar antarproduk tidak terdeteksi, jadi jawabannya tetap dibaca. Nilai yang dikoreksi setelah dibaca
dicatat di `data/eval/answer_reviews.csv` beserta alasannya. Kunci yang diubah setelah jawaban dibaca diberi
keterangan di kolom `catatan`, lalu semua versi dinilai ulang dengan kunci yang sama.

Semua versi diuji dengan soal yang sama:

1. RAG dasar.
2. RAG dengan pencarian yang diperbaiki.
3. RAG nomor 2 yang juga boleh menghitung. Versi ini dibuat supaya agen dibandingkan dengan RAG terbaik,
   bukan dengan RAG yang memang tidak disuruh menghitung.
4. Agen pertama, bebas mencari sampai 6 langkah.
5. Agen yang pencariannya dibatasi, dibuat setelah langkah agen pertama dibaca.
6. RAG nomor 3 yang membaca 40 potongan dan menyambung potongan yang bersebelahan (`rag_joined`).
7. RAG nomor 6 yang halamannya dibaca per sel tabel dan per kolom (`rag_layout`).
8. RAG nomor 7 yang membaca seluruh dokumen dari produk yang disebut di pertanyaan (`rag_full_document`).

Untuk nomor 6 hanya pencariannya yang diuji. Kalau agen ternyata tidak lebih baik, hasil itu tetap dilaporkan.

## Rencana uji jawaban berikutnya
Ditulis 25 Desember 2026, sebelum satu pun jawaban dari nomor 6 sampai 8 diminta. Rencana sebelumnya, membandingkan nomor 3
dengan nomor 6, diganti karena nomor 7 dan 8 menemukan bukti yang lebih lengkap. Perintah untuk LLM sama dengan nomor 3.

1. **Memilih versi dengan 60 soal lama.** Nomor 7 dan 8 menjawab semua soal satu kali. Yang dipilih adalah yang jawaban
   benarnya lebih banyak dan tetap menolak 12 dari 12 soal. Kalau seri, yang dipilih nomor 7 karena bacaannya lebih pendek.
   Targetnya **44 dari 48 (92%)**. Sebelumnya 42.
2. **Paling banyak satu kali perbaikan.** Kalau masih ada kesalahan yang penyebabnya umum, versi terpilih boleh diperbaiki dan
   diuji lagi dengan soal lama.
3. **Menilai dengan 60 soal baru.** Versi terpilih dan nomor 3 menjawab semua soal satu kali. Targetnya **46 dari 50 (92%)**, dan
   selisihnya diperiksa dengan uji McNemar. Versi terpilih dipakai di aplikasi kalau jawaban benarnya lebih banyak daripada
   nomor 3 dan penolakannya tidak berkurang. Setelah langkah ini tidak ada yang diubah lagi.
4. **Bahasa sehari-hari.** Versi terpilih dan nomor 3 menjawab soal lama yang ditulis ulang. Agen (nomor 5) menyusul di hari
   berikutnya karena jatah gratisnya 500 permintaan per hari. Langkah 1 sampai 4 memakai sekitar 410.

Angka dari soal lama bisa terlalu bagus, karena soal itu juga dipakai untuk mencari penyebab kesalahan. **Yang dilaporkan sebagai
kemampuan sistem adalah hasil di soal baru**, tercapai atau tidak targetnya.

**Jalannya rencana, 26 Desember 2026:**

- **Langkah 1.** Nomor 7 benar di 47 dari 48 soal lama dan nomor 8 di 48. Keduanya menolak 12 dari 12 soal. Yang terpilih
  nomor 8. Semua jawabannya dibaca, dan tidak ada nilai dari program yang perlu dikoreksi.
- **Langkah 2.** Jawaban nomor 8 tidak ada yang salah, tetapi halaman yang disebutnya hanya tepat di 44 dari 48 soal. Dua di
  antaranya (Q12 dan Q36) terjadi karena Tabungan Kerjasama ikut dibaca padahal yang ditanya Tabungan Raya, sama-sama milik
  Bank Raya. Di Q36 angkanya bahkan diambil dari produk yang salah, dan hanya kebetulan sama. Sejak itu, produk yang namanya
  tertulis lengkap di pertanyaan didahulukan. Hasilnya: 48 jawaban benar dan 46 halaman tepat. **Versi ini dikunci sebelum
  menjawab satu pun soal baru.**
- **Langkah 3.** Nomor 8 benar di **48 dari 50 soal baru (96%)**, jadi targetnya tercapai. Nomor 3 benar di 43. Keduanya menolak
  10 dari 10 soal. Selisihnya belum terbukti nyata dari 50 soal ini saja (6 membaik, 1 memburuk, nilai p 0,125). Syarat untuk
  dipakai di aplikasi terpenuhi, dan sejak itu aplikasi memakai nomor 8.
- **Langkah 4.** Dengan bahasa sehari-hari, nomor 8 benar di 47 dari 48 soal dan nomor 3 di 36. Agen (nomor 5) menyusul
  tanggal 27 Desember dan benar di 39. Selisihnya dengan nomor 3 belum terbukti nyata (nilai p 0,51).

Di langkah 3 dan 4, tujuh jawaban yang dinilai benar oleh program ternyata salah setelah dibaca. Semua angka di atas sudah
memakai koreksi itu. Pembahasannya ada di notebook 04, dan untuk agen di notebook 03.

Agen masih memakai pencarian nomor 2. Kalau versi terpilih mengalahkannya, itu belum berarti RAG lebih baik daripada agen, karena
bacaan keduanya berbeda.

## Uji tambahan untuk agen
Ditulis 27 Desember 2026, sebelum agen (nomor 5) menjawab satu pun soal baru.

Dengan bahasa sehari-hari, agen benar di 8 dari 10 soal perbandingan dan nomor 3 hanya di 2. Soalnya cuma 10, dan kelompok ini
dilihat terpisah setelah hasilnya keluar. Di 12 soal perbandingan yang baru, nomor 3 justru benar di 8. Karena itu agen juga
menjawab 60 soal baru, masing-masing satu kali, tanpa ada yang diubah.

- **Pembandingnya nomor 3**, karena model dan pencariannya sama.
- **Ukuran utamanya jawaban benar dari 50 soal baru**, diperiksa dengan uji McNemar. Agen disebut lebih baik hanya kalau jawaban
  benarnya lebih banyak dan nilai p-nya di bawah 0,05.
- **Untuk 12 soal perbandingan, batasnya selisih 2 soal.** Keunggulan agen disebut bertahan kalau ia benar di 10 soal atau lebih,
  tidak terlihat lagi kalau 7 sampai 9, dan berbalik kalau 6 atau kurang.
- Semua jawabannya dibaca, dan nilainya dikoreksi dengan aturan yang sama seperti versi lain.
- Hasilnya dilaporkan apa pun jadinya. Aplikasinya tetap memakai nomor 8.

**Hasilnya:** agen benar di 46 dari 50 soal baru dan nomor 3 di 43 (4 membaik, 1 memburuk, nilai p 0,375). Jadi agen tidak
disebut lebih baik secara keseluruhan. Di 12 soal perbandingan, agen benar di 11 dan nomor 3 di 8, jadi keunggulannya di sana
bertahan. Agen menolak 10 dari 10 soal. Semua jawabannya dibaca, dan tidak ada nilai dari program yang perlu dikoreksi.
Pembahasannya ada di notebook 03.

## Batasan
- Asisten ini bukan penasihat keuangan. Ia boleh membandingkan fakta, tetapi tidak menyarankan
  produk mana yang sebaiknya dibeli.
- Isi dokumen berlaku pada tanggal unduh. Biaya dan bunga bisa berubah.
- Tabel yang berupa gambar tidak terbaca sebagai teks. Contohnya tabel biaya kartu CIMB Niaga dan
  tabel manfaat Hanwha. Tidak ada soal yang diambil dari sana.
- Sebagian halaman berkolom dua, sehingga kalimatnya tercampur saat dibaca program. Akibatnya nyata:
  di dokumen Kartu Kredit BCA, catatan biaya tarik tunai "untuk jenis kartu (A) & (G)" terbaca tepat
  sebelum aturan denda keterlambatan, dan agen mengira denda itu hanya untuk dua jenis kartu. Nomor 7 dan 8
  sudah membaca kolom dan sel tabel secara terpisah, nomor 1 sampai 6 belum.
- Dua dokumen Astra Life menyimpan isi halaman sebelahnya di luar area yang tampak. Teks itu dibuang
  saat membaca PDF, supaya nomor halaman yang disebut tidak salah.
