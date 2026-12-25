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

Cara menilai soal bahasa sehari-hari ditetapkan sebelum jawabannya diminta: RAG terbaik (nomor 3 di
bawah) dan agen terakhir (nomor 5) menjawab semua soalnya satu kali. Yang dibandingkan adalah jumlah
jawaban benar dari 48 soal, dengan uji McNemar untuk melihat apakah selisihnya bisa jadi kebetulan.
Perintah, alat, dan pencariannya tidak diubah.

**Soal baru.** Soal lama ikut dipakai untuk memilih pengaturan pencarian. Karena itu dibuat 60 soal lain dalam bahasa
sehari-hari (`data/eval/questions_new.csv`, kode N01 sampai N60): 38 fakta, 12 perbandingan, dan 10 yang harus ditolak.
Soal ini dikunci sebelum pencarian yang baru diukur dan tidak dipakai untuk memilih pengaturan apa pun.

Cara menilainya juga ditetapkan sebelum jawabannya diminta: versi nomor 3 dan nomor 6 di bawah menjawab semua soal baru satu
kali dengan perintah yang sama. Yang dibandingkan adalah jumlah jawaban benar dari 50 soal (uji McNemar), jumlah penolakan yang
berhasil dari 10 soal, dan panjang bacaannya. Versi nomor 6 baru menjadi pilihan utama kalau jawaban
benarnya lebih banyak dan penolakannya tidak berkurang.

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
6. RAG nomor 3 yang membaca 40 potongan dan menyambung potongan yang bersebelahan (`rag_joined`). Sejauh ini baru
   pencariannya yang diuji.

Kalau agen ternyata tidak lebih baik, hasil itu tetap dilaporkan.

## Batasan
- Asisten ini bukan penasihat keuangan. Ia boleh membandingkan fakta, tetapi tidak menyarankan
  produk mana yang sebaiknya dibeli.
- Isi dokumen berlaku pada tanggal unduh. Biaya dan bunga bisa berubah.
- Tabel yang berupa gambar tidak terbaca sebagai teks. Contohnya tabel biaya kartu CIMB Niaga dan
  tabel manfaat Hanwha. Tidak ada soal yang diambil dari sana.
- Sebagian halaman berkolom dua, sehingga kalimatnya tercampur saat dibaca program. Akibatnya nyata:
  di dokumen Kartu Kredit BCA, catatan biaya tarik tunai "untuk jenis kartu (A) & (G)" terbaca tepat
  sebelum aturan denda keterlambatan, dan agen mengira denda itu hanya untuk dua jenis kartu.
- Dua dokumen Astra Life menyimpan isi halaman sebelahnya di luar area yang tampak. Teks itu dibuang
  saat membaca PDF, supaya nomor halaman yang disebut tidak salah.
