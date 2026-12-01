# Perbandingan SVM dan Random Forest 3 sensor: 10 vs 30 siklus

**Tanggal: 1 Desember 2026.** Status: **riset offline selesai, bukan model produksi**.

## Tujuan

Membandingkan apakah AI Test E-Nose dapat meningkatkan akurasi
dengan memperpanjang waktu dari **10 siklus (5 menit)**
menjadi **30 siklus (15 menit)**, tetap memakai tiga sensor
**TGS822, TGS2602, dan TGS816**, serta fitur terpilih
yang sama **sebanyak 24**. Enam fitur MQ8 tidak disertakan
di kedua konfigurasi.

## Metodologi

- Sumber: **228 CSV** pengguna, masing-masing 900 sampel
  dan 30 siklus lengkap, dengan label terbaru setelah
  perubahan 23 file M-TEM menjadi D-TEM.
- Training: **A+B = 156 file**; evaluasi historis: **C = 72 file**.
- **46 rekaman C yang sementara dikarantina tetap dimasukkan**
  berdasarkan tabel fitur serta arsip file checksum-verifikasi;
  tidak melakukan seleksi evaluasi menurut hasil prediksi.
- Ekstraksi fitur menggunakan implementasi **C++ embedded yang sama**:
  - 10 siklus: 300 ADC pertama;
  - 30 siklus: 900 ADC.
- Dataset dan label sama; fitur diambil dari 3 sensor yang sama.
- Parameter SVM dan RF dipilih via **LeaveOneGroupOut(origin)**
  menggunakan **data training A+B saja** dan macro-F1 sebagai
  kriteria utama, balanced accuracy sebagai kriteria sekunder.
- Kelompok C sudah berkali-kali ditinjau sebelum eksperimen ini.
  Angka C **hanya indikatif/historis**, bukan evaluasi independen
  model final pada data baru.

## Parameter terpilih

| Konfigurasi | SVM RBF | Random Forest |
|---|---|---|
| 10 siklus | C=0,3; gamma=0,03 | 48 pohon; depth=4 |
| 30 siklus | C=0,3; gamma=0,03 | 48 pohon; depth=4 |
| Jumlah fitur | 24 | 24 |
| Support vectors / total node 30 siklus | 128 support vectors | 1.012 node |

## Hasil validasi silang training A+B

| Metrik | SVM10 | SVM30 | RF10 | RF30 |
|---|---:|---:|---:|---:|
| Accuracy | 67,31% | **67,95%** | **67,31%** | 63,46% |
| Balanced accuracy | **67,29%** | **68,48%** | **66,56%** | **63,02%** |
| Macro F1 | **67,45%** | **68,64%** | **66,43%** | **63,20%** |

Model SVM mengalami sedikit peningkatan CV saat memakai 30
siklus. Sebaliknya, Random Forest justru menurun pada CV.

## Hasil diagnostik historis pada 72 data C

| Metrik | SVM 10 siklus | SVM 30 siklus | RF 10 siklus | RF 30 siklus |
|---|---:|---:|---:|---:|
| Accuracy | 45,83% (33/72) | **48,61% (35/72)** | 36,11% (26/72) | **37,50% (27/72)** |
| Balanced accuracy | 55,17% | **57,47%** | 47,13% | **48,28%** |
| Macro F1 | 45,62% | **48,66%** | 34,19% | **36,61%** |
| Recall Dark | 31,03% | **34,48%** | 13,79% | **24,14%** |
| Recall Light | 100% | 100% | 100% | 100% |
| Recall Medium | 34,48% | **37,93%** | **27,59%** | 20,69% |

SVM 30 siklus mempunyai confusion matrix dengan
urutan baris aktual dan kolom prediksi
`[Dark, Light, Medium]`:

| Aktual \ Prediksi | Dark | Light | Medium |
|---|---:|---:|---:|
| Dark | 10 | 7 | 12 |
| Light | 0 | 14 | 0 |
| Medium | 2 | 16 | 11 |

Secara diagnostik, **SVM30 hanya meningkatkan 2,78 poin
persentase** dibanding SVM10, meskipun pengambilan
berlangsung **3 kali lebih lama**.
Model SVM30 masih memprediksi banyak Dark dan Medium
secara keliru sebagai Light atau kelas lainnya.

## Catatan untuk perangkat ATmega2560

- Konfigurasi SVM lokal COM3 masih menggunakan
  **AI Test 10 siklus / 5 menit**, dengan parameter
  embedded historis 30 fitur dan 125 support vectors.
- Model eksperimen 30 siklus tiga sensor saat ini memakai
  **24 fitur dan 128 support vectors**, yang **belum sesuai**
  dengan validasi jumlah fitur dan SV yang di-hardcode
  pada classifier firmware.
- Untuk mengimplementasikan SVM30 fisik harus:
  ubah durasi AI Test menjadi 15 menit,
  ekspor model yang kompatibel, audit flash/SRAM,
  uji ulang prediksi native vs embedded AVR,
  dan barulah pertimbangkan flash. Tindakan tersebut
  **tidak dilakukan dalam eksperimen ini**.
- Rekomendasi: **pertahankan AI Test 5 menit sementara**
  dan alihkan prioritas ke fitur baseline-corrected,
  pemanfaatan 10 sensor secara tepat,
  konfirmasi label roasting, serta data validasi
  baru yang benar-benar independen.

## Artefak dan reproduksi

Skrip:
`scripts/svm30_three_sensor_benchmark_20261201.py`
dan `scripts/test_svm30_three_sensor_benchmark_20261201.py`.

Perintah eksperimen (folder proyek `D:\ENOSE\svm30`):

`python scripts/svm30_three_sensor_benchmark_20261201.py --extract`

`python scripts/svm30_three_sensor_benchmark_20261201.py --train`

Output lokal privat:
`private/svm10_relabel_20261201/svm30_three_sensor_20261201`,
termasuk `features30_228.json`, `evaluation_manifest.json`,
`predictions_C72_30cycle.csv`, dua model joblib,
dan native feature extractor.

**Tidak ada pengubahan dataset, perpindahan file C,
modifikasi kalibrasi, atau flash firmware COM3.**
