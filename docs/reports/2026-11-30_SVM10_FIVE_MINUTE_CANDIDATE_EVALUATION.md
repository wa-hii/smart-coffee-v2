# Eksperimen AI Test 10 siklus (5 menit) — ATmega2560 Embedded SVM

**Status 30 November 2026:** source/build **PASS**; validasi
retrospektif tersedia; **NOT APPROVED FOR PRODUCTION / NO FLASH**.
Branch khusus: `firmware/atmega2560-svm10`. Branch
`firmware/atmega2560-svm30` tetap dipertahankan.

## Perubahan skema (AI Test saja)

| Parameter | 30 siklus historis | 10 siklus kandidat |
|---|---|---|
| Siklus AI Test | 30 | **10** |
| Purging per siklus | 25 detik | 25 detik |
| Collecting per siklus | 5 detik | 5 detik |
| ADC per AI Test | 900 | **300** |
| Durasi nominal | 15 menit | **5 menit** |
| Fitur | 30 | **30**, tetap |
| Sensor model | TGS822, TGS2602, TGS816, MQ8 | sama |
| Status Nextion | SVM30 | **SVM10 LOCAL**, ETA **05:00** |
| Take Data common profile | 30 siklus | **30 siklus**, tidak diubah |

Profil standalone memang mematikan Take Data karena
tidak ada Raspberry Pi/receiver penyimpanan. Branch
`firmware/pi5-rf500` untuk dua alat Pi tidak diubah.

Konfigurasi baru:
`scripts/platformio_svm10_v7.ini`,
environment `svm10_v7_candidate`,
`-DEMBEDDED_SVM_CYCLES=10`. Source feature extractor
menerima 10 atau 30 siklus dengan 30 fitur identik.
Normalisasi skala visual waveform 0..255 tidak
mengubah ADC mentah yang masuk model.

## Evaluasi model lama pada 10 siklus pertama

Model SVM asli adalah **SVM 30-feature trained on 30
cycles**, 125 support vector, gamma 0.1, C=1.
Model **tidak dilatih ulang** pada firmware kandidat;
hanya fitur agregatnya dihitung dari 10 siklus
pertama. Distribusi rata-rata/simpangan baku
antar-siklus, khususnya `tgs816_global_range`,
dapat berubah ketika panjang jendela berkurang.

Audit menggunakan 199 CSV asli (masing-masing
900 baris) dari `data/dataset sorting` di checkout
riset asal. Semua sumber divalidasi terhadap SHA256
golden yang telah dikunci. Kode C++ native yang
sama dipakai untuk menguji input 900 dan 300 baris
tanpa Arduino atau serial port.

- Parity model 30 siklus terhadap golden: **199/199**.
- Hasil model 30 vs model sama dengan hanya
  10 siklus: **23/199 label prediksi berubah**.
- Balanced accuracy berdasarkan label yang
  tercatat di seluruh 199: **79,19% → 75,84%**.
- Pada subset c (66 rekaman, tidak pernah
  digunakan untuk fitting ulang dalam pekerjaan
  ini), hasil model lama pada 10 siklus:
  balanced accuracy **83,02%**, macro F1 **77,62%**,
  recall Dark **94,44%**, Light **92,86%**,
  Medium **61,76%**.
- **PENTING:** sumber pelatihan awal model SVM
  user-supplied 30 siklus tidak tersedia lengkap
  untuk diaudit. Tidak ada jaminan subset c
  benar-benar bebas dari data training model
  lama. Angka tersebut hanya **retrospektif**,
  tidak boleh disebut akurasi holdout independen
  ataupun akurasi produksi.

## Pelatihan ulang SVM 10 siklus: eksperimen diblokir

Melatih model **baru** dengan parameter yang dikunci
sebelum evaluasi, StandardScaler lalu SVC RBF
`C=1, gamma=0.1, class_weight=balanced`:

- Fit hanya **133 rekaman a+b**; sumber mentah
  hash-pinned, fitur native dari 300 baris pertama.
- Cross-validation `LeaveOneGroupOut(origin)`
  pada a+b: balanced accuracy **66,25%**.
- Evaluasi **66 rekaman c** yang tidak masuk fit:
  balanced accuracy **43,23%**, macro F1 **32,28%**,
  accuracy **33,33%**.
- Confusion c urutan [Dark, Light, Medium]:
  `[[12,1,5],[6,8,0],[13,19,2]]`.
  Hanya **2 dari 34 Medium** terklasifikasi Medium.

**Keputusan:** model retraining baru **DITOLAK**
sebagai model deploy. Parameter dan artefaknya
tersimpan privat hanya sebagai bukti riset.
Model pretrained lama dengan 10-siklus
tetap **kandidat uji teknis**, bukan model
yang sudah terbukti 10-siklus. Tidak ada
optimisasi hiperparameter menggunakan subset c.

## Gate perangkat dan keamanan

- Native test menerima 300 valid, menolak
  299, 301, fase salah, indeks salah, siklus
  salah, ADC invalid/non-numerik; **PASS**.
- Build AVR 10 siklus: **SUCCESS**,
  **50.618 B Flash / 4.237 B global SRAM**.
- Build dan regresi profil 30 siklus:
  **SUCCESS / PASS**.
- Model/timing/sumber UI di profil 30
  tidak berubah karena default
  `EMBEDDED_SVM_CYCLES=30`.
- HMI V7 menggunakan komponen grafik
  `pTestRun.s0` id10 empat kanal,
  yang tetap membutuhkan **TFT V7 benar-benar
  terpasang** pada LCD tipe NX4827T043_011.
- Windows tidak mendeteksi COM aktif pada
  pemeriksaan 30 November malam; tidak
  ada flashing, reset, USB open, valve
  switching atau AI Test fisik baru.
- Masalah kelistrikan COM3 saat pergantian
  purging→collecting dan risiko prediksi
  Medium masih perlu evaluasi lapangan.

## Paket lokal (di-ignore dari Git)

`D:\ENOSE\svm30\private\svm10_candidate\release_20261130\`

Berisi `svm10_v7_candidate_atmega2560.hex`,
`RoastSense_NX4827T043_011_V7.tft`
dan `manifest.json` dengan SHA256 serta
`not_approved_for_flash`. HEX kandidat SHA256:
`ae1b9652e3bb75813b36b29416f0deb60e4905b78996a5751914fa6500be57c4`.

Laporan dataset granular, native replayer,
header retraining 10-siklus dan model joblib
disimpan **privat** (tidak di-push GitHub).

**Syarat promosi berikutnya:** uji lintas
perangkat pada Light/Medium/Dark menggunakan
10 siklus, cek perbedaannya terhadap
30 siklus pada sampel/kemasan yang sama,
pastikan sensor dan valve/USB aman, dan
evaluasi model yang valid terhadap shift
antar-hardware. Jangan flash versi kandidat
sebelum gate tersebut terpenuhi.
