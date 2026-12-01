# Alternatif klasifikasi roasting Smart Coffee E-Nose

**Tanggal:** 1 Desember 2026

**Status:** eksperimen penelitian offline; **tidak di-deploy** ke ATmega2560

## Tujuan

Mengidentifikasi apakah algoritma selain SVM RBF dan Random Forest
lebih baik membedakan **Light / Medium / Dark** dalam
konfigurasi **AI Test 10 siklus (5 menit)** yang tetap dipertahankan.

Ini merupakan uji **algoritma**, bukan pengujian
sensor baru atau pipeline fitur baru.

## Data dan rancangan

- 156 rekaman A+B pada dataset lama dengan label terbaru
  setelah pengguna melakukan perubahan M-TEM -> D-TEM.
- ZIP tambahan 23 rekaman dari 25–26 November 2026
  (9 Light-MING, 14 Medium-MING; tanpa Dark).
  **Tiga pasangan Medium berulang** mempunyai `sample_id+batch_id` sama.
- Untuk **perbandingan adil 12 kandidat algoritma**,
  digunakan **satu rekaman representatif dari masing-masing
  20 kombinasi sample_id+batch_id ZIP** sehingga total 176
  rekaman untuk training fold (156 lama + 20 ZIP unik).
  Ketiga rekaman tambahan yang berulang **tetap tersimpan**
  dan **sudah digunakan dalam eksperimen retraining 179 rekaman
  sebelumnya**, tetapi tidak dihitung ganda dalam *screening* ini.
- Data evaluasi selalu **156 rekaman lama** secara out-of-origin,
  memakai `LeaveOneGroupOut(origin)`.
  Jika origin validasi adalah MING, **seluruh MING ZIP
  juga ditahan dari data training fold**.
- Tidak ada penggunaan 72 rekaman C historis sebagai
  penguji, pemilih parameter, atau penentu pemenang eksperimen ini.
  C sudah berulang kali diperiksa sebelumnya dan
  **tidak dianggap holdout independen**.
- 24 fitur C++ native dari TGS822, TGS2602, TGS816,
  10 siklus pertama (300 sampel). MQ8 tidak digunakan.
  Belum mencakup keseluruhan 10 sensor fisik.
- Penilaian menggunakan accuracy, balanced accuracy,
  macro-F1, dan recall per roast.

## Hasil validasi silang berdasarkan origin

Seluruh kandidat diuji pada fold dan rekaman
validasi yang sama. Angka berikut berasal dari
`private/svm10_relabel_20261201/compact_classifier_uniform_weights_20261201/manifest.json`.

| Kandidat | Balanced accuracy | Macro F1 | Accuracy |
|---|---:|---:|---:|
| **Extra Trees** (48 pohon, kedalaman 4) | **67,32%** | **67,41%** | **67,95%** |
| **SVM RBF** (C=0,3, gamma=0,03) | **65,84%** | **66,11%** | **66,67%** |
| Gradient Boosting (45 pohon, depth=2) | 62,52% | 61,82% | 63,46% |
| Linear SVM (C=1) | 61,17% | 60,44% | 62,82% |
| LDA dengan shrinkage otomatis | 60,03% | 61,43% | 60,90% |
| Logistic Regression (C=10) | 58,52% | 59,09% | 59,62% |
| PLS-DA (4 komponen) | 54,82% | 50,92% | 57,69% |

Ada 12 konfigurasi diuji secara keseluruhan.
Model terbaik *pada screening ini* adalah
**Extra Trees**, tetapi selisih balanced accuracy
terhadap SVM RBF hanya **1,48 poin persentase**.
Selisih accuracy hanya **2 dari 156 file**.
Ini **tidak cukup** untuk mengklaim kemenangan
yang akan bertahan pada data baru.

### Recall untuk dua model teratas

| Kelas | Extra Trees | SVM RBF |
|---|---:|---:|
| Dark | 41/59 = **69,49%** | 41/59 = **69,49%** |
| Light | 40/52 = **76,92%** | 40/52 = **76,92%** |
| Medium | 25/45 = **55,56%** | 23/45 = **51,11%** |

**Medium tetap menjadi masalah terbesar.** Jadi,
masalah akurasi rendah tidak bisa diselesaikan
hanya dengan menukar nama algoritma.

## Mengapa fitur lebih prioritas daripada CNN/LSTM

Sistem sensor fisik mempunyai **10 kanal**,
tetapi classifier yang diuji hanya memakai **24 fitur
dari 3 sensor**. Banyak fitur TGS822 saling
berkorelasi tinggi dan berada dalam skala ADC
absolut, sementara ada bukti pergeseran sinyal
antar-batch.

Eksperimen tambahan ZIP menunjukkan **13/23** rekaman
mempunyai fitur `|z|>3` terhadap training lama.
Pola Light dan Medium pada TGS822/TGS816 juga
berbeda cukup besar antar kelompok akuisisi.
Hal ini harus ditinjau sebelum menambah kerumitan model.

Usulan pipeline pembelajaran berikut, **belum
diimplementasikan/diukur pada uji ini**:

1. Ekstrak **semua 10 kanal** dengan protokol
   AI Test 10 siklus yang sama.
2. Koreksi baseline setiap siklus menggunakan
   median 5 sampel purging terakhir.
3. Turunkan fitur perubahan collecting–purging,
   response relatif terhadap baseline, kemiringan
   sinyal, puncak respons, AUC respon,
   variasi antar siklus, dan recovery.
4. Hilangkan fitur yang identik/berkorelasi,
   evaluasi kelayakan tiap sensor di dalam
   CV training saja, tanpa kebocoran dari
   sesi atau data evaluasi.
5. Bandingkan lagi **Extra Trees**, **SVM RBF**,
   serta boosting pohon kecil; bila memakai
   Raspberry Pi, boleh menambahkan XGBoost/
   LightGBM. CNN/LSTM baru dipertimbangkan
   bila ada jauh lebih banyak rekaman independen.
6. Lakukan uji final pada sampel kopi baru,
   identitas roasting fisik tervalidasi,
   origin/batch/sesi atau hari terpisah
   dari model development.

## ATmega2560 dan deployment

Extra Trees pada model eksperimen tersimpan
dengan **48 pohon, max_depth=4**; butuh konversi
ke C++ dengan node di Flash/PROGMEM dan audit
Flash/SRAM/latensi sebelum dapat dijalankan
di ATmega2560.

Spesifikasi ATmega2560 adalah 256 KB Flash,
8 KB SRAM, dan 4 KB EEPROM. Ini **bukan bukti**
model Extra Trees tertentu pasti muat, karena
firmware LCD, ADC, stack, dan runtime
berbagi memori yang sama.

**SVM RBF tetap masuk akal sebagai baseline**
karena jarak akurasinya sangat kecil. Alternatif
Linear SVM/logistic regression jauh lebih
ringan tetapi belum mengalahkan SVM RBF
berdasarkan fitur saat ini.

Keputusan: **jangan flash model baru**.
Pertahankan Take Data 30 siklus (15 menit) dan
AI Test 10 siklus (5 menit) sementara.

## Reproduksi dan artefak

Skrip penelitian:

`scripts/screen_compact_coffee_classifiers_20261201.py`

`scripts/test_compact_coffee_classifier_screening_20261201.py`

Perintah di `D:\ENOSE\svm30`:

`python scripts/screen_compact_coffee_classifiers_20261201.py --uniform-groups --out private/svm10_relabel_20261201/compact_classifier_uniform_weights_20261201`

`python scripts/test_compact_coffee_classifier_screening_20261201.py`

Output, termasuk model Extra Trees dan SVM terpilih,
manifest metrik lengkap, serta checksum, tersimpan
**privat lokal** dan tidak dipush ke GitHub:

`D:\ENOSE\svm30\private\svm10_relabel_20261201\compact_classifier_uniform_weights_20261201`

Terdapat satu eksperimen awal yang menggunakan
23 rekaman berbobot per grup untuk model yang
mendukung sample_weight dan 20 rekaman unik
untuk model tanpa sample_weight. Karena
kebijakan bobotnya tidak sepenuhnya identik,
**hasil eksperimen awal tidak digunakan
sebagai kesimpulan akhir**; hasil 20 batch unik
di laporan inilah yang menjadi perbandingan utama.
