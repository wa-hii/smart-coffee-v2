# SVM10 retraining setelah koreksi M-TEM menjadi D-TEM

Tanggal: **1 Desember 2026**. Branch riset:
`research/svm10-retrain-relabel-20261201`.
**Status: retraining dan evaluasi selesai; model baru TIDAK DIPROMOSIKAN.**

## Tujuan dan provenance

Melatih model Light/Medium/Dark SVM berbasis 10 siklus pertama
dengan label CSV terbaru setelah pemilik dataset meminta
23 file M-TEM diubah menjadi D-TEM (20.688 baris).
Kebenaran level roasting yang diubah belum diverifikasi dengan
bukti sampel fisik independen; koreksi tersebut adalah keputusan
pelabelan pemilik dataset, bukan hasil pengukuran roasting.

Sumber data langsung dan read-only:
`D:\ENOSE\smart-coffee-v2-hardware\smart-coffee-v2-hardware\data\dataset sorting`.
Manifest koreksi label yang diverifikasi:
`private\m_tem_to_d_tem_relabel_backups\backup_20261201_213055_013892\manifest.json`
pada checkout sumber. Semua 23 hasil koreksi dicocokkan
dengan SHA256 pada manifest sebelum ekstraksi fitur.

## Audit data

| Tahap | Jumlah |
|---|---:|
| CSV di semua status (kept/maybe/excluded) | 366 |
| Kandidat status kept | 232 |
| Tidak lengkap, dikeluarkan | 4 |
| CSV valid 30 siklus x 30 sampel | **228** |
| Jenis origin–roasting | 20 |
| Training kohort A+B | **156** |
| Evaluasi kohort C | **72** |

Jumlah kelas training: **Dark 59, Light 52, Medium 45**.
Jumlah kelas evaluasi: **Dark 29, Light 14, Medium 29**.
Tiap CSV valid memiliki 900 baris asli, urutan purging 25 detik,
collecting 5 detik, indeks siklus benar, dan 10 nilai ADC lengkap.
Input SVM10 adalah **300 baris awal** yang dikompilasi dengan
akumulator fitur C++ embedded yang sama dengan ATmega2560.
Sebanyak **30 fitur absolut ADC** digunakan, tidak melakukan
baseline correction atau modifikasi sensor data mentah.
Keempat file incomplete tidak digunakan.

Training hanya A+B; C tidak masuk fitting scaler, SVM,
atau pemilihan hyperparameter. Kelompok asal berbeda batch
(A/B batch 60/70 dan C batch 80/90), serta pasangan
origin–batch tidak menyeberang split. Akan tetapi independensi
perangkat, spesimen fisik, dan risiko drift belum dipastikan.
Beberapa rekaman D-TEM memiliki origin/roast/batch sama
karena koreksi label; tidak ditemukan duplikat jejak ADC persis,
dan origin-disjoint CV mencegah grup origin tersebut
terpisah antarfold training/CV.

## Pelatihan & pemilihan model tanpa data C

Algoritma: `StandardScaler` (fit training saja) +
`SVC(kernel=rbf, class_weight=balanced)`.
Grid telah ditentukan sebelum melihat hasil evaluasi C:
`C=[0.3,1,3,10]` dan `gamma=[0.03,0.1]`.
Delapan kandidat dievaluasi menggunakan
`LeaveOneGroupOut(origin)` pada A+B; kriteria seleksi
**macro F1** lalu balanced accuracy agregat lintas origin.

Model dengan hasil CV tertinggi:

| Parameter | Hasil |
|---|---|
| C | 3 |
| gamma | 0.03 |
| Support vectors | 108 |
| Fitur | 30 |
| CV origin-disjoint balanced accuracy | **66,23%** |
| CV origin-disjoint macro-F1 | **66,37%** |

SVM fit akhir menggunakan 156 file A+B dan disimpan
sebagai `svm10_20261201_trainAB156.joblib` privat.
Header C++ model terlatih juga diekspor privat tetapi
**tidak dipasang pada firmware dan tidak digunakan
untuk build/flash fisik**.

## Evaluasi sekali pada 72 data kohort C

| Metrik | Hasil |
|---|---:|
| Accuracy | **36,11% (26/72)** |
| Balanced accuracy | **47,13%** |
| Macro F1 | **33,71%** |
| Recall Dark | **34,48% (10/29)** |
| Recall Light | **100% (14/14)** |
| Recall Medium | **6,90% (2/29)** |

Confusion matrix, baris aktual dan kolom prediksi
dengan urutan `[Dark, Light, Medium]`:

| Aktual \ Prediksi | Dark | Light | Medium |
|---|---:|---:|---:|
| Dark | 10 | 16 | 3 |
| Light | 0 | 14 | 0 |
| Medium | 2 | 25 | 2 |

Model menghasilkan **55 prediksi Light dari 72**,
dan hanya mengenali **2 dari 29** Medium.
Maka **GAGAL** sebagai pengganti model COM3.

## Pemeriksaan deskriptif tambahan (bukan pemilihan model)

Pada **72 file C yang sama**, firmware SVM10
lama (koefisien model yang semula dilatih pada
30 siklus, diuji memakai 10 siklus) mendapat:
accuracy **68,06% (49/72)**,
balanced accuracy **72,33%**,
macro-F1 **69,51%**;
recall Dark **62,07%**, Light **92,86%**,
Medium **62,07%**.
**Catatan penting:** asal training model user-supplied
lama tidak sepenuhnya dapat diaudit, sehingga
**hasil ini BUKAN jaminan evaluasi independen**.
Ini hanya pembanding diagnostik pada label baru,
bukan alasan melakukan tuning terhadap kohort C.
Hasil historis **73,87%** dari dataset sebelum
koreksi label tidak lagi langsung sebanding.

Distribusi fitur berbeda cukup besar:
**25/72** file C memiliki setidaknya satu nilai
fitur dengan |z| > 3 berdasarkan scaler train A+B;
**3/72** file memiliki |z| > 5.
Pada sumber C origin TEM, model baru memprediksi
seluruh 16 file sebagai Light walau terdapat
13 Dark dan 3 Light. Pada MUK, keenam file Medium
diprediksi Light. Ini menunjukkan kegagalan
generalisasi dan potensi shift dataset, tetapi
belum membuktikan akar penyebab fisiknya.

## Keputusan dan tindakan berikutnya

1. **Jangan upload model baru** ke COM3; firmware
   aktif pada perangkat tidak diubah dalam sesi ini.
2. Konfirmasi label 23 file TEM dengan catatan
   roasting asli/identitas sampel, bukan prediksi AI.
3. Audit efek batch/perangkat, suhu, kelembapan,
   dan baseline antarkohort. Uji spesimen serta
   hardware independen, dengan tiap roasting
   berulang pada origin yang sama.
4. Model kandidat selanjutnya harus dipilih dan
   dibekukan pada training/CV, lalu dievaluasi
   **sekali** pada dataset prospektif yang benar-benar baru.
5. Periksa kompatibilitas float32 dan penggunaan
   Flash/SRAM apabila nanti ada kandidat yang
   lolos gate akurasi, sebelum membuat HEX.

## Reproduksibilitas dan keamanan

Skrip riset di branch:
`scripts/svm10_relabel_export_20261201.py`,
`scripts/train_evaluate_svm10_relabel_20261201.py`,
`scripts/diagnose_svm10_relabel_20261201.py`.
Output privat lokal, tidak di-Git:
`D:\ENOSE\svm30\private\svm10_relabel_20261201\`.
Semua raw CSV hanya dibaca, tidak dimodifikasi
oleh retraining. Tidak ada port serial, flash,
EEPROM, kalibrasi, Nextion, valve atau Raspberry Pi
yang digunakan dalam proses training/evaluasi.
