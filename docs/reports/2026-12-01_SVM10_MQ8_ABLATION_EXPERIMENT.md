# Eksperimen SVM10 dan Random Forest tanpa fitur MQ8 (1 Desember 2026)

## Pertanyaan

Apakah mengeluarkan seluruh fitur sensor MQ8 dari training
meningkatkan akurasi klasifikasi *roast level* Light/Medium/Dark
di Smart Coffee E-Nose?

**Hasil:** penghapusan MQ8 memberi peningkatan diagnostik
SVM dari **36,11% ke 45,83% accuracy**, tetapi Random Forest
turun dari **37,50% menjadi 36,11%**. Keduanya
**belum memenuhi standar deployment**.

## Sumber data dan batas uji

- 228 file valid setelah relabel M-TEM menjadi D-TEM.
- Training: 156 rekaman cohort A+B.
- Perbandingan diagnostik: seluruh 72 rekaman cohort C,
  **termasuk 46 file C yang dikarantina**; tidak memilih
  subset 26 file yang benar saja.
- Cohort C **sudah diperiksa sebelumnya** dalam audit dan
  tuning riset lainnya. Hasilnya **tidak boleh disebut
  evaluasi holdout baru yang benar-benar independen**.
- Sama-sama menggunakan ekstraksi 10 siklus pertama
  dari CSV 30-siklus melalui C++ embedded; 300 sampel.
- Pilihan hyperparameter diputuskan hanya dengan
  `LeaveOneGroupOut(origin)` pada 156 data A+B.
- Nilai ADC, nama CSV, label, file karantina, dan
  firmware COM3 **tidak diubah**.

## Fitur yang digunakan

Fitur embedded semula berjumlah **30** dengan sumber sensor:
**TGS822, TGS2602, TGS816, MQ8**. Meskipun perangkat
memiliki **10 kanal ADC**, pipeline 30 fitur yang
diuji saat ini **belum menggunakan semua 10 sensor**.
Ini krusial untuk interpretasi hasil.

Enam fitur MQ8 yang dikeluarkan dari model:

1. `mq8_max_mean`
2. `mq8_AUC_mean`
3. `mq8_early_mean`
4. `mq8_purging_mean_mean`
5. `mq8_late_mean`
6. `mq8_std_mean`

Model baru menggunakan **24 fitur tersisa** yang
berasal dari **3 sensor** (TGS822, TGS2602, TGS816),
bukan seluruh 9 sensor fisik lainnya.
MQ8 hanya dikeluarkan dari input ML; tidak
ada pelepasan sensor fisik.

## Hyperparameter terpilih berdasarkan validasi training

| Model | 30 fitur (dengan MQ8) | 24 fitur (tanpa MQ8) |
|---|---|---|
| SVM RBF | C=3, gamma=0.03 | C=0.3, gamma=0.03 |
| Random Forest | 24 pohon, max_depth=6 | 48 pohon, max_depth=4 |

RF menggunakan min_samples_leaf=2,
class_weight=balanced_subsample, max_features=sqrt.
SVM menggunakan StandardScaler yang di-fit hanya
pada data training di tiap fold, SVC class_weight=balanced.
Semua kandidat telah dibatasi sebelum evaluasi C.

## Validasi silang training A+B (lebih cocok untuk memilih model)

| Metrik | SVM 30 | SVM 24 | RF 30 | RF 24 |
|---|---:|---:|---:|---:|
| Accuracy | 66,03% | **67,31%** | 65,38% | **67,31%** |
| Balanced accuracy | 66,23% | **67,29%** | 65,12% | **66,56%** |
| Macro F1 | 66,37% | **67,45%** | 65,01% | **66,43%** |

## Pembanding diagnostik C (72 file historis)

| Metrik | SVM 30 | SVM 24 | RF 30 | RF 24 |
|---|---:|---:|---:|---:|
| Accuracy | 36,11% | **45,83%** | **37,50%** | 36,11% |
| Balanced accuracy | 47,13% | **55,17%** | **48,28%** | 47,13% |
| Macro F1 | 33,71% | **45,62%** | **36,71%** | 34,19% |
| Recall Dark | 34,48% | 31,03% | 24,14% | 13,79% |
| Recall Light | 100% | 100% | 100% | 100% |
| Recall Medium | 6,90% | **34,48%** | 20,69% | 27,59% |

Confusion matrix SVM tanpa MQ8, aktual baris,
prediksi kolom [Dark, Light, Medium]:

| Aktual \ prediksi | Dark | Light | Medium |
|---|---:|---:|---:|
| Dark | 9 | 9 | 11 |
| Light | 0 | 14 | 0 |
| Medium | 2 | 17 | 10 |

Pada model SVM tanpa MQ8, **33/72** prediksi
benar, dibandingkan **26/72** semula.
Medium membaik dari 2/29 menjadi 10/29,
sedangkan Dark turun dari 10/29 menjadi 9/29.

## Keterbatasan perangkat

- SVM model baru memakai **128 support vectors** dan
  **24 fitur**. Firmware embedded aktif saat ini
  secara eksplisit memeriksa **125 SV dan 30 fitur**;
  model baru **tidak dapat langsung dipasang**
  dengan sekadar mengganti header.
- Tabel support vector float32 saja ≈12.288 byte,
  belum termasuk scaler, koefisien, intercept,
  stack, kode, dan runtime. Ukuran HEX final,
  stack, dan RAM tidak diuji pada eksperimen ini.
- RF tanpa MQ8 memiliki **48 pohon**,
  **992 simpul total**, kedalaman maksimum 4.
  Estimasi sangat kasar bila dikemas 12 byte/simpul
  ≈11.904 byte, belum termasuk overhead;
  *bukan* jaminan muat di AVR.
- Disarankan tetap mempertahankan model lama pada
  COM3 sambil menjalankan validasi pengukuran
  fisik prospektif dan audit baseline sensor.

## Kesimpulan

Menghilangkan MQ8 **layak diteliti lebih lanjut**,
terutama karena 23 dari 25 rekaman C yang memiliki
fitur |z|>3 didominasi anomali fitur MQ8.
Tetapi bukan bukti MQ8 rusak atau mesti dilepas:
RF tidak meningkat pada data C, dan SVM tetap
memiliki recall Medium 34,48% saja.
Kenaikan performa juga mencakup efek perubahan
hyperparameter sehingga bukan pengukuran kausal
sensor tunggal.

Langkah berikut: audit sinyal mentah dan baseline MQ8,
uji ketiga sensor yang dipakai vs seluruh 10 sensor,
validasi label roasting, dan siapkan cohort prospektif
baru **yang tidak digunakan tuning**.

## Reproduksi

Skrip:
`scripts/svm10_no_mq8_ablation_20261201.py`
dan `scripts/test_svm10_no_mq8_integrity_20261201.py`.

Artefak hasil dan dua model eksperimental disimpan
privat, **tidak di-push ke GitHub**, pada:
`D:\ENOSE\svm30\private\svm10_relabel_20261201\no_mq8_ablation_20261201`
(`ablation_manifest.json`, `svm_no_mq8.joblib`,
`rf_no_mq8.joblib`, dan 72 prediksi CSV).

**Status: penelitian offline saja, tidak ada
flash COM3 atau perubahan data maupun hardware.**
