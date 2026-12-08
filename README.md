# Klasifikasi Chord Gitar (Chroma, MFCC, SVM)

Proyek Pengenalan Pola: modelling (Jupyter Notebook) dan aplikasi web Flask sesuai Bab III laporan.

## Struktur

```
chord-classifier/
├── core/                        # dipakai bersama modelling & web
│   ├── config.py                # semua parameter (3.3, 3.6, 3.7) + baca/tulis config.json
│   ├── preprocessing.py         # mono, resample 22.050, trim 30 dB, durasi, normalisasi
│   ├── features.py              # Chroma (24), MFCC (26), gabungan (50)
│   ├── svm.py                   # SVM SMO + one-vs-one + Platt scaling (buatan sendiri)
│   ├── evaluation.py            # metrik, stratified k-fold, grid search + perluasan rentang
│   └── predict.py               # ChordClassifier (dipakai notebook 07)
├── modelling/
│   ├── data/archive/            # dataset: Training/ dan Test/ (jangan di-commit)
│   ├── common.py                # fungsi pembantu notebook
│   ├── 01_verifikasi_data.ipynb ... 08_validasi_implementasi.ipynb
│   └── results/                 # tabel & gambar untuk Bab IV
├── artifacts/                   # jembatan modelling -> web (3.5.1)
│   ├── model.joblib             # SVC + 28 pasang A,B Platt + urutan kelas
│   ├── scaler.joblib            # rata-rata & simpangan baku data latih
│   └── config.json              # parameter preprocessing & fitur, skenario terpilih
├── web/
│   ├── app.py                   # create_app(); model dimuat sekali saat start
│   ├── models.py                # 6 tabel sesuai Tabel 3.4 + data awal
│   ├── keamanan.py              # token CSRF + Content-Security-Policy (KNF-04)
│   ├── auth/routes.py           # registrasi, login, logout (KF-01–03)
│   ├── klasifikasi/
│   │   ├── validasi.py          # WAV, ≤5 MB, 1–5 detik (KF-06)
│   │   ├── service.py           # core -> scaler -> model -> top-5
│   │   └── routes.py            # unggah/rekam, periksa, hasil (KF-04–10)
│   ├── riwayat/routes.py        # simpan, tampil, cari, saring, hapus (KF-11–14)
│   ├── templates/               # login, registrasi, beranda, klasifikasi, hasil, riwayat
│   ├── static/css/style.css
│   └── static/js/               # recorder.js (rekam -> WAV), klasifikasi.js, riwayat.js
├── database/                    # schema_sqlite.sql & schema_mysql.sql (Tabel 3.4) untuk dokumentasi
├── tests/                       # BB-01–BB-25, uji nonfungsional, basis data, unit core (pytest)
└── requirements.txt
```

## Aplikasi web

```bash
pip install -r requirements.txt
python web/app.py                          # buka http://127.0.0.1:5000
flask --app web.app impor-dataset          # isi ulang tabel sampel_audio & fitur dari results/
pytest                                     # 47 pengujian: BB-01–BB-25, KNF, basis data, unit core
```

- Basis data SQLite dibuat otomatis di `web/instance/chord.db` saat pertama dijalankan (±10 detik), berisi
  6 tabel sesuai Tabel 3.4: `chord` (8 kelas), `model` (3 skenario dari `results/04_skema1.json`),
  `sampel_audio` (1.760 berkas) dan `fitur` (1.759 × 3 vektor) dari `results/`, serta `pengguna` dan
  `riwayat_klasifikasi` yang terisi saat aplikasi dipakai. Model aktif = isi `artifacts/config.json`.
  Kunci asing ditegakkan (`PRAGMA foreign_keys=ON`). Buka berkasnya dengan DB Browser for SQLite.
- **MySQL/XAMPP:** pengaturan ada di berkas `.env` (contoh di `.env.contoh`). Berkas `.env` bawaan sudah
  berisi `CHORD_DATABASE_URL=mysql+pymysql://root:@localhost/chord_db?charset=utf8mb4`, jadi cukup Start
  MySQL di XAMPP, buat `chord_db` (atau impor `database/schema_mysql.sql`), lalu `python web/app.py`.
  Baris ` * Basis data: ...` saat aplikasi mulai menunjukkan basis data yang sedang dipakai.
  Untuk kembali ke SQLite, beri tanda `#` pada baris tersebut.
- Perekaman mikrofon butuh *secure context*: buka lewat `http://127.0.0.1` / `localhost`, atau HTTPS
  bila diakses dari perangkat lain.
- Tidak ada CDN, font, atau layanan luar; CSP `default-src 'self'` memastikannya (KNF-04).
- Untuk deployment, isi variabel lingkungan `CHORD_SECRET_KEY` dan jalankan dengan server WSGI
  (mis. `waitress-serve --call web.app:create_app` di Windows atau gunicorn di Linux).

## Modelling

```bash
pip install -r requirements.txt
# salin dataset lengkap ke modelling/data/archive/{Training,Test}/<Chord>/*.wav
cd modelling
jupyter notebook          # atau buka folder modelling/ di VS Code
```

Jalankan notebook **berurutan** (Run All per notebook). Setiap notebook membaca hasil notebook
sebelumnya dari `results/`, jadi notebook yang sudah selesai tidak perlu diulang.

| Notebook | Isi | Bahan untuk |
|---|---|---|
| `01_verifikasi_data` | metadata.csv: kelas, gitar, sumber, durasi, sampling rate | 4.2 (Tabel 3.1) |
| `02_pilih_durasi` | banding durasi 1/2/3 detik, simpan durasi terpilih | 4.3 |
| `03_ekstraksi_fitur` | fitur S1/S2/S3 → fitur.npz, gambar chromagram & MFCC | 4.3–4.4 |
| `04_skema1_holdout` | grid search 5-fold di data latih, uji sekali di data uji | 4.7 |
| `05_skema2_nested_cv` | nested 5×5 fold (paling lama) | 4.7 |
| `06_evaluasi` | tabel metrik, selisih skema, kesalahan chord mirip, pemilihan model | 4.7, 3.9.3 |
| `07_latih_final` | latih model terpilih → `artifacts/` untuk web | 4.5.5 |
| `08_validasi_implementasi` | bukti implementasi sendiri sama dengan pustaka | 4.4–4.5 |

Pengaturan ada di sel pertama tiap notebook: `DATA` (folder dataset bila tidak di
`modelling/data/archive`) dan `N_JOBS` (jumlah core, -1 = semua).
Hasil ringkas untuk laporan ada di `modelling/results/06_ringkasan.md`.

**Perkiraan waktu** (1.760 berkas, 2 core): 04 sekitar 2 menit, 05 sekitar 5 menit. Notebook 04–07
hanya butuh `results/fitur.npz`, jadi bisa diulang tanpa data audio latih.

## Yang dibangun sendiri vs memakai pustaka

| Bagian | Status | Validasi (08) |
|---|---|---|
| Pangkas hening, penyamaan durasi, normalisasi | sendiri (numpy) | – |
| MFCC: pre-emphasis, framing, Hamming, FFT, filter Mel, log, DCT | sendiri | identik dengan librosa (selisih ~1e-7) |
| Chroma: pemetaan 252 bin → 12 kelas, normalisasi, peringkasan | sendiri | matriks identik dengan librosa |
| SVM: bentuk dual (SMO), kernel RBF, one-vs-one, bobot kelas | sendiri | prediksi 100% sama dengan scikit-learn |
| Platt scaling + penggabungan peluang 8 kelas | sendiri | – |
| Stratified k-fold, grid search, metrik | sendiri | metrik sama dengan sklearn.metrics |
| Baca berkas & resampling | librosa | – |
| Constant-Q Transform | librosa | – |

scikit-learn hanya dipakai di `08_validasi_implementasi.ipynb` sebagai pembanding.

## Catatan penting (perlu disesuaikan di laporan)

1. **Sampling rate asli berbeda-beda** (16.000 Hz dan 44.100 Hz). Rekaman 16 kHz tidak punya
   isi di atas 8 kHz, sehingga MFCC bisa membedakan *perangkat*, bukan chord. Karena itu filter
   Mel dibatasi **0–8.000 Hz** (`mel_fmax`). Tambahkan ke 3.6.2 / 4.4.2.
2. **Log pada MFCC memakai desibel** (10·log10) dan **DCT ortonormal**, sama seperti librosa.
3. **Chroma memakai energi |X|²** dari CQT (sesuai kata "energi" di 2.5.2).
4. **Saat grid search, prediksi memakai voting** (tanpa Platt) agar cepat. Model akhir dan
   evaluasi data uji memakai Platt scaling + peluang tertinggi (3.7 langkah 6).
5. **Nama gitar diambil dari nama berkas** `<Chord>_<Gitar>_<Petikan>.wav`; gitar dengan kata
   `Plug` (plugin) atau `GB`/`BG` (GarageBand) dianggap virtual, sesuai deskripsi Kaggle
   (bagian sintetis dibuat dengan GarageBand dan plugin). Setelah nama yang ditulis tidak
   konsisten digabung, data latih = 15 nyata + 30 virtual, data uji = 5 + 5.
   Cek `results/01_ringkasan.json` setelah data latih lengkap.
   Beberapa nama berkas memuat spasi atau titik ganda (mis. `F_Classic_Jo_1..wav`); sudah ditangani.
6. **Bias SVM pada kasus semua α di batas C** memakai titik tengah seperti LIBSVM; scikit-learn
   memilih nilai lain. Hanya terjadi pada kombinasi yang sangat lemah (mis. C=0,1, γ=0,001) dan
   tidak memengaruhi model terpilih.
7. **Aturan pemilihan model (06):** F1 macro skema 1 tertinggi; bila selisih ≤ 1 poin persen,
   pilih yang selisih antarskemanya lebih kecil. Sebutkan angka "1 poin persen" di 3.9.3.
8. Bila parameter terbaik ada di tepi grid, rentang otomatis diperluas satu tingkat dan pencarian diulang
   (`grid_search_expand` di `core/evaluation.py`, sesuai 3.7). Dipakai di notebook 04 dan 05.
9. Notebook 04–07 hanya butuh `results/fitur.npz`, jadi bisa dijalankan ulang tanpa data audio latih.
