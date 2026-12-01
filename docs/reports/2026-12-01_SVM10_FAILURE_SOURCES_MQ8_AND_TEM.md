# Audit sumber penurunan akurasi SVM10 — 1 Desember 2026

## Interpretasi yang wajib dijaga

**Data yang salah diprediksi bukan otomatis data rusak.**
Audit ini menelusuri kasus kesalahan model pada evaluasi C
dan menjalankan simulasi penghapusan kelompok **hanya
terhadap validasi silang kelompok A+B**, bukan pemilihan
model berdasarkan data C. Tidak ada CSV, model, ataupun
firmware COM3 yang dimodifikasi.

Evaluasi merupakan hasil dataset user-directed setelah
23 rekaman `M-TEM` diubah menjadi `D-TEM`. Status label
roasting **belum diverifikasi independen** terhadap
catatan proses roasting/sampel fisik.

Sumber audit privat:
`private/svm10_relabel_20261201/failure_triage_20261201.json`.
Skrip reproduksi:
`scripts/audit_svm10_failure_sources_20261201.py`.

## Kesalahan aktual model pada 72 data C

Sebanyak **46/72** diprediksi salah; akurasi **36,11%**.

| Kategori data | Salah / Total | Pola dominan |
|---|---:|---|
| **D-TEM** | **13/13** | Seluruhnya menjadi Light |
| **M-GRB** | **10/11** | Hampir semua salah, terutama Light |
| **M-CAT** | **7/7** | Seluruhnya Light |
| **M-MUK** | **6/6** | Seluruhnya Light |
| **M-GAW** | **4/5** | Mayoritas Light |
| D-GAW | 2/6 | Sebagian Light |
| D-GRB | 2/5 | Light/Medium |
| D-TOR | 2/3 | Medium |

Kesalahan mencakup:
- **25 Medium** salah menjadi Light;
- **16 Dark** salah menjadi Light;
- 2 Medium menjadi Dark;
- 3 Dark menjadi Medium.

Contoh batch paling jelas:

- `c/kept/M-MUK_B80.csv` sampai `M-MUK_B85.csv`:
  **6/6 Medium diprediksi Light**.
- `c/kept/D-TEM_B80.csv` dan
  `c/kept/D-TEM_B80_RELABELED_FROM_M-TEM.csv`;
  juga B81 dengan dua rekaman serupa,
  serta B82–B90: **13/13 Dark menjadi Light**.
- `c/kept/M-CAT_B80.csv`, B81, B82,
  B86, B87, B88, B89: **7/7 menjadi Light**.
- `c/kept/M-GRB_B80.csv`, B82–B90:
  10/11 M-GRB salah, kebanyakan menjadi Light
  (B80 menjadi Dark).

File-file C tersebut adalah **kasus kegagalan
generalisasi**, bukan bukti mereka menyebabkan
model belajar salah.

## Pergeseran fitur MQ8

Sebanyak **25 dari 72** file C memiliki fitur
`|z|>3` terhadap scaler model yang hanya
di-fit pada training A+B. Sebanyak 17 dari
25 file ekstrem juga salah prediksi.

Pada **23 dari 25** file ekstrem, fitur yang
menjadi paling ekstrem berasal dari **MQ8**
(12 `mq8_purging_mean_mean`,
7 `mq8_AUC_mean`,
3 `mq8_early_mean`,
1 `mq8_std_mean`).
Sisanya 1 TGS2602 dan 1 TGS816.

Contoh median MQ8 purging pada 10 siklus
pertama, unit fitur ADC hasil native:

| Origin–kelas | Median A | Median B | Median C |
|---|---:|---:|---:|
| Medium–MUK | 15472,77 | 15133,30 | **9941,03** |
| Dark–TEM | 15072,04 | 15752,55 | **12648,16** |
| Medium–GRB | 16335,32 | 14775,82 | **13973,66** |

Ini mengindikasikan pergeseran domain/baseline
dan membuat pembelajaran pada fitur ADC
absolut rentan. **Belum membuktikan MQ8 rusak**;
perlu konfirmasi catu daya, kalibrasi, pemanasan,
siklus purge, perubahan hardware, dan
temperatur/kelembapan.

## Dataset training yang perlu diverifikasi lebih dahulu

**11 file hasil konversi M-TEM → D-TEM** terdapat
pada training A+B (6 kelompok A, 5 kelompok B).
Dalam simulasi validasi silang *leave-one-origin-out*,
**10/11 file tersebut salah diprediksi**:
9 sebagai Medium, 1 Light, dan hanya 1 Dark.

Enam kelompok A:
- `D-TEM_B60_RELABELED_FROM_M-TEM.csv`
- `D-TEM_B61_RELABELED_FROM_M-TEM.csv`
- `D-TEM_B62_RELABELED_FROM_M-TEM.csv`
- `D-TEM_B62_20261019_175906.csv`
- `D-TEM_B63_RELABELED_FROM_M-TEM.csv`
- `D-TEM_B64.csv`

Lima kelompok B:
- `D-TEM_B70.csv`, B71, B72, B74, B75

**Ini tidak membuktikan label Dark salah.**
Fold tersebut justru menahan seluruh origin TEM,
sehingga mengukur kemampuan transfer dari
origin lain ke TEM. Harus periksa catatan
roasting asli dan identitas setiap sampel.

Ada juga **empat D-TEM asli** pada training:
B60–B63; keberadaan batch origin sama dengan
hasil konversi B60–B63 menuntut
verifikasi run dan provenance meskipun
jejak sensor antarfile tidak identik persis.

## Simulasi sensitivitas training-only

Baseline terpilih: SVM RBF C=3, gamma=0.03,
OOF `LeaveOneGroupOut(origin)` pada 156 data A+B:
macro-F1 **66,37%**, balanced accuracy **66,23%**.

Semua simulasi menggunakan hyperparameter
yang sama dan mengevaluasi 156 rekaman training
yang sama sebagai validation OOF.
Kolom di bawah adalah **selisih poin persentase
macro-F1**, bukan akurasi evaluasi C:

| Kelompok dikeluarkan dari fitting per fold | Jumlah | Δ macro-F1 CV |
|---|---:|---:|
| Semua D-TEM training | 15 | **+1,69 pp** |
| Hanya 6 D-TEM hasil relabel di A | 6 | **+1,25 pp** |
| Semua 11 D-TEM hasil relabel | 11 | **−0,67 pp** |
| Medium–GRB training | 5 | −0,86 pp |
| Medium–GAW training | 8 | −2,46 pp |

Interpretasi: data D-TEM secara gabungan
**berpengaruh terhadap batas keputusan**,
tetapi efeknya kecil dan tidak konsisten.
Menghapus semua rekaman hasil relabel justru
**memperburuk** validasi silang training.
Tidak cukup dasar untuk menyebut 23 file
konversi sebagai *penyebab* turunnya
akurasi atau menyarankan penghapusan.

## Prioritas tindak lanjut

1. Cocokkan **23 label D-TEM hasil konversi**
   dengan label fisik saat roasting: suhu,
   tingkat roasting, tanggal, kemasan,
   run_id, foto/catatan laboratorium.
   File incomplete B73 tetap dilarang training.
2. Audit **MQ8** dan baseline mentah pada batch
   A/B versus C, terutama M-MUK_B80–B85,
   M-GRB_B80–B90 dan D-TEM_B80–B90.
3. Periksa kondisi 10 ADC, suhu, kelembapan,
   alat, waktu sampling, purging dan collecting;
   normalisasi fitur hanya dari training.
4. Jangan menghapus rekaman salah prediksi
   hanya karena mereka sulit diklasifikasikan.
5. Setelah label terbukti dan domain shift
   ditangani, buat data uji prospektif baru
   yang tidak dipakai tuning model.

Status akhir: **tidak ada satu file pun
yang dapat dibuktikan sebagai penyebab tunggal**.
Model SVM10 retraining tetap ditolak untuk
deployment; firmware COM3 tidak diubah.
