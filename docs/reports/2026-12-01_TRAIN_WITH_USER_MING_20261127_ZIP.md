# Retraining E-Nose menggunakan ZIP data MING 25–26 November 2026

**Tanggal analisis:** 1 Desember 2026

**Sumber pengguna:** `data 20261127cek.zip`
**Status:** **empat model tiga kelas benar-benar dilatih ulang; hasil belum layak deployment**

## 1. Validasi dan provenance sumber

File ZIP yang diunggah pengguna sudah dicocokkan dengan
`C:\Users\wahyu\Downloads\data 20261127cek.zip`:
**SHA-256 identik**,
`91da2f718ce15a32c9b2551bea047243d8be27b5ab7a7b71b5abd5f82d5616a6`,
ukuran **594.198 byte**.

ZIP terdiri dari 46 berkas: 23 rekaman CSV
dan 23 berkas metadata `.csv.json` pendamping.
Masing-masing rekaman mempunyai 900 sampel lengkap:
30 siklus x (25 sampel purging + 5 sampel collecting).

| Label yang ada dalam ZIP | Rekaman | Catatan |
|---|---:|---|
| Light–MING | **9** | B01–B09 |
| Medium–MING | **14** | B01–B11 dan tiga rekaman pengulangan |
| Dark–MING | **0** | Dark **tidak tersedia** |
| Total | **23** | 20 grup `sample_id + batch_id` unik |

Pengulangan pada **M-MING B07, B09, B10**
memiliki timestamp akuisisi berbeda dan bukan
duplikat persis dari ADC. Semua 23 digunakan,
tetapi setiap pasangan label–batch diberi
total sample_weight=1; masing-masing rekaman
ulang mempunyai bobot 0,5.

Untuk seluruh 23 CSV, hasil pemeriksaan:
- Nama file, `sample_id`, `roast_level`,
  `origin=MING` dan `batch_id` konsisten;
- `csv_sha256` dalam metadata sama persis dengan CSV;
- 900 timestamp berurutan naik;
- urutan `run_id, phase, sample_idx` valid;
- 10 kolom ADC numerik valid, dan metadata
  melaporkan nol baris suhu/kelembapan hilang.

**Identitas roasting secara fisik belum diverifikasi
secara independen**; label mengikuti berkas pengguna.

## 2. Data yang digunakan pada retraining

ZIP baru **tidak mengandung Dark** sehingga **tidak
boleh dipakai sendirian untuk model 3 kelas**.
Data tersebut diintegrasikan sebagai tambahan
training pada sumber lama A+B yang sudah divalidasi.

| Roast | A+B lama | ZIP tambahan | Total training baru |
|---|---:|---:|---:|
| Dark | 59 | 0 | **59** |
| Light | 52 | 9 | **61** |
| Medium | 45 | 14 | **59** |
| **Total** | **156** | **23** | **179** |

Fitur model: **24 fitur dari TGS822, TGS2602
dan TGS816**, **tanpa MQ8**, sesuai eksperimen
sebelumnya. Hardware 10 kanal tetap tidak berubah.
Ekstraksi fitur baru menggunakan implementasi
**native C++ production yang sama** dengan
firmware embedded, untuk kedua horizon:

- AI Test **10 siklus (5 menit)**, 300 sampel pertama;
- AI Test **30 siklus (15 menit)**, 900 sampel penuh.

Parameter baseline **tidak dituning ulang**
berdasarkan cohort C ataupun ZIP:
SVM RBF C=0,3 gamma=0,03 class_weight=balanced;
RF 48 pohon depth=4 leaf_min=2
class_weight=balanced_subsample.

## 3. Validasi silang yang adil terhadap model sebelumnya

Model lama dan model baru dibandingkan pada
**156 rekaman A+B lama yang sama** dalam
validasi silang `LeaveOneGroupOut(origin)`.
Saat origin MING divalidasi, 23 tambahan
MING seluruhnya dikeluarkan dari training fold.
Jadi **tidak ada kebocoran origin** dari ZIP baru.

| Model | Balanced accuracy sebelum ZIP | Sesudah ZIP | Selisih |
|---|---:|---:|---:|
| **SVM10, 3 sensor** | 67,29% | **65,00%** | −2,28 pp |
| **SVM30, 3 sensor** | 68,48% | **66,12%** | −2,36 pp |
| RF10, 3 sensor | 66,56% | **59,45%** | −7,11 pp |
| RF30, 3 sensor | 63,02% | **59,80%** | −3,21 pp |

**Penambahan rekaman MING justru menurunkan
performa CV pada origin lainnya** di konfigurasi
fitur dan model yang diuji. Ini tidak berarti
rekamannya rusak: dapat menandakan pergeseran
distribusi, keterbatasan fitur, atau variasi
label/batch; penyebabnya belum dipastikan.

## 4. Hasil deskriptif pada cohort C historis

Kohort C **sudah diperiksa berkali-kali** dalam
eksperimen sebelumnya. Ke-46 rekaman yang
dikarantina tetap dimasukkan melalui feature
audit yang sudah dipin. **Hasil berikut bukan
uji independen baru atau dasar untuk mengubah
hyperparameter**.

| Model | Sebelum ZIP | Sesudah ZIP |
|---|---:|---:|
| SVM10 | 45,83% | **43,06%** (31/72) |
| SVM30 | 48,61% | **47,22%** (34/72) |
| RF10 | 36,11% | **31,94%** (23/72) |
| RF30 | 37,50% | **30,56%** (22/72) |

## 5. Apakah model mampu mengenali data ZIP sendiri?

Untuk diagnosis tambahan, masing-masing
`batch_id` B01–B11 baru ditahan seluruhnya
secara bergiliran, lalu diprediksi menggunakan
model yang dilatih pada A+B lama dan
batch ZIP lainnya. Karena ZIP hanya berisi
Light dan Medium, hasil ini **bukan pengukuran
akurasi klasifikasi tiga kelas yang seimbang**
atau tes prospektif independen.

| Model | Benar dari 23 pengujian batch-terpisah | Recall Light | Recall Medium |
|---|---:|---:|---:|
| SVM10 | 8/23 = **34,78%** | 6/9 | 2/14 |
| SVM30 | 7/23 = **30,43%** | 6/9 | 1/14 |
| RF10 | 11/23 = **47,83%** | 7/9 | 4/14 |
| RF30 | 13/23 = **56,52%** | 7/9 | 6/14 |

Ini mengindikasikan **kesulitan generalisasi
Medium–MING**, bukan bukti data harus dihapus.

## 6. Indikasi perubahan kondisi sensor

Dari 23 rekaman baru, **13 memiliki paling tidak
satu fitur dengan |z| > 3** berdasarkan scaler
yang di-fit hanya pada 156 rekaman A+B lama
(24 fitur tanpa MQ8). Tiga rekaman mencapai
|z| > 5. Fitur dominan yang menyimpang berasal
dari TGS822, TGS2602, dan TGS816.

Contoh median fitur 10 siklus pada origin MING:

| Sinyal | Lama Light | ZIP Light | Lama Medium | ZIP Medium |
|---|---:|---:|---:|---:|
| TGS822 purge mean | 13.248 | 13.520 | 14.892 | 12.145 |
| TGS822 collect max | 13.461 | 14.200 | 15.147 | 12.575 |
| TGS816 collect delta | 175,85 | 496,20 | 471,20 | 252,35 |

Beberapa pola Light/Medium bergeser secara
berlawanan dari dataset sebelumnya.
Seluruh **9 Light** direkam 26 November 2026,
sementara **10 dari 14 Medium** direkam
25 November dan **4 Medium** pada 26 November.
Variabel hari/sesi/lingkungan berpotensi menjadi
perancu. Perlu pemeriksaan perangkat,
baseline, kondisi ruangan, dan bukti roasting.

## 7. Keputusan dan keselamatan deployment

- **Keempat model baru berhasil dilatih**
  menggunakan seluruh 23 rekaman ZIP plus
  156 rekaman training lama.
- Model tidak lolos gate akurasi, sehingga
  **TIDAK di-flash ke ATmega2560 COM3**.
- Model penelitian punya jumlah support vector
  berbeda dari model lama: SVM10 **154 SV**,
  SVM30 **152 SV**, fitur **24**. Firmware
  saat ini memiliki kontrak fixed 30 fitur
  dan 125 SV, jadi belum kompatibel langsung.
- Arsip ZIP asli, model joblib, nilai fitur,
  manifest, CSV prediksi, dan checksum
  disimpan **privat di Windows**.
- Tidak ada penambahan otomatis ke
  `data/dataset sorting/kept`. Keseluruhan
  dataset lama dan karantina C tetap utuh;
  ZIP sebagai sumber training tersimpan terpisah.

## 8. Artefak dan cara reproduksi

Lokasi privat:
`D:\ENOSE\svm30\private\svm10_relabel_20261201\new_ming_20261127_training_3s`

Artefak:
- `SOURCE_ORIGINAL_data_20261127cek.zip`
  (copy asli, SHA-256 diverifikasi);
- `new_ming_23_verified_features.json`
  (fitur10/fitur30 dari 23 CSV);
- `training_manifest.json`
  (evaluasi lengkap);
- `SVM_10cycles_3s.joblib`,
  `SVM_30cycles_3s.joblib`;
- `RandomForest_10cycles_3s.joblib`,
  `RandomForest_30cycles_3s.joblib`;
- file CSV prediksi per model.

Skrip reproduksi yang aman:
`scripts/train_with_uploaded_ming_20261127.py`
dan `scripts/test_uploaded_ming_training_integrity.py`.
Jalankan dalam `D:\ENOSE\svm30` hanya jika
output target baru disiapkan:

`python scripts/train_with_uploaded_ming_20261127.py --extract`

`python scripts/train_with_uploaded_ming_20261127.py --train`

`python scripts/test_uploaded_ming_training_integrity.py`

**Saran berikutnya:** jangan menyingkirkan data
berdasarkan salah prediksi. Verifikasi level
roasting dengan catatan fisik, bangun fitur
baseline-corrected, audit perbedaan hari/sesi,
dan uji model terpilih dengan dataset
prospektif yang belum dilihat.
