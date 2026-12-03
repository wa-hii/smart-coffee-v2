# Analisis SVM10 khusus kopi Toraja (TOR) vs SVM10 seluruh origin

**Tanggal:** 3 Desember 2026
**Status:** Eksperimen offline; model dan firmware ATmega2560 aktif tidak diubah, tidak flash COM4.

## Konteks

Jika kopi yang diuji **selalu Toraja**, tujuan klasifikasi adalah
**Light / Medium / Dark**, bukan klasifikasi origin.
Model khusus Toraja berpotensi lebih sederhana karena tidak perlu
belajar variasi antar-origin, tetapi dengan data lebih sedikit
risiko overfitting meningkat. Itu diuji secara kuantitatif di bawah.

Model global yang dipakai sebagai pembanding:
SVM10 RBF berbasis 179 rekaman berbagai origin,
sensor **TGS822, TGS2602, TGS816**, fitur **24**, tanpa fitur MQ8.
Hash sumber joblib:
\`4a91639d1c294294b1c5e77ff5c5e9a05ec24eb7808d74ea88a02f731add45c1\`.

Data TOR diperoleh dari dataset terverifikasi berisi
228 rekaman, dengan **34 rekaman TOR**:
- A+B training: **26** (Dark 7, Light 9, Medium 10).
- C historis diagnostik: **8** (Dark 3, Light 5, **tanpa Medium**).

Semua model mengambil fitur dari **10 siklus pertama = 5 menit**.
Tidak ada perubahan dataset mentah, model aktif, atau firmware.

## Eksperimen 1 — SVM TOR-only parameter sama dengan global

SVM TOR-only dilatih hanya pada 26 rekaman A+B Toraja,
StandardScaler dihitung dari training dalam setiap fold,
C = 0,3, gamma = 0,03 (identik dengan model global).

| Evaluasi | Global multi-origin (179 training) | TOR-only (26 training) |
|---|---:|---:|
| Akurasi training A+B TOR (resubstitution) | 20/26 = 76,92% | 20/26 = 76,92% |
| C diagnostik, 8 TOR identik | **7/8 = 87,50%** | 6/8 = 75,00% |
| Leave-one-batch-out TOR A+B (13 batch) | Tidak dihitung dengan protokol retraining setara | 17/26 = 65,38% |

Pada leave-one-batch-out TOR-only dengan parameter tetap,
Dark = 0/7; Light = 8/9; Medium = 9/10.
Artinya, TOR-only tidak otomatis lebih baik, terlebih
untuk Dark pada batch yang belum dilihat.

## Eksperimen 2 — Tuning SVM TOR-only berdasarkan batch, C tidak dipakai tuning

Grid: C dalam {0,3; 1; 3; 10} dan gamma
dalam {0,003; 0,01; 0,03; 0,1} = **16 kombinasi**.

Validasi utama memakai *nested leave-one-batch-out*:
13 fold luar; di setiap fold dilakukan pencarian
parameter lewat leave-one-batch-out pada fold training.
Tidak ada sampel dari batch uji luar yang masuk
scaling/tuning/training fold itu.
Skor utama pemilihan parameter adalah macro F1.

| Metrik TOR-only setelah tuning | Hasil |
|---|---:|
| Akurasi nested CV, A+B 26 TOR | **20/26 = 76,92%** |
| Balanced accuracy nested CV | **75,34%** |
| Macro F1 nested CV | **76,09%** |
| Recall Dark nested CV | **4/7 = 57,14%** |
| Recall Light nested CV | **8/9 = 88,89%** |
| Recall Medium nested CV | **8/10 = 80,00%** |
| Parameter final, dipilih hanya dari A+B | **C = 10; gamma = 0,1** |
| Kesesuaian pada 26 data training (bukan uji) | 26/26 = 100% |
| Diagnostik C TOR (8, tanpa Medium) | **6/8 = 75,00%** |
| Global multi-origin pada C TOR yang sama | **7/8 = 87,50%** |

Confusion matrix nested CV (baris = sebenarnya, kolom = prediksi;
urutan Dark, Light, Medium):

| Sebenarnya \ Prediksi | Dark | Light | Medium |
|---|---:|---:|---:|
| Dark | 4 | 0 | 3 |
| Light | 0 | 8 | 1 |
| Medium | 1 | 1 | 8 |

Pada C historis, TOR-only mendeteksi Dark 1/3 dan Light 5/5,
sedangkan global SVM mendeteksi Dark 2/3 dan Light 5/5.
Karena **Medium tidak ada di C**, akurasi C tidak bisa mengukur
kemampuan membedakan ketiga tingkat roasting di masa depan.

## Batas interpretasi

1. Total 26 TOR untuk training sangat kecil untuk membangun
   generalisasi yang andal; hasil CV bisa berubah besar karena
   satu-dua rekaman. Pemisahan berdasarkan batch ID bukan
   jaminan bahwa bahan fisiknya benar-benar independen.
2. Kelompok C pernah terpapar dalam analisis sebelumnya,
   sehingga **bukan holdout independen baru**. C hanya diagnostik.
3. Ground-truth relabel roasting pada dataset sumber **belum
   diverifikasi kembali secara fisik**.
4. Akurasi 100% training TOR-only **bukan** akurasi lapangan.
5. Ini bukan pengujian AVR fisik dan bukan bukti kalibrasi
   confidence/probabilitas model.

## Rekomendasi

Untuk saat ini **jangan mengganti firmware/embedded SVM10 global**
hanya berdasarkan hasil eksperimen TOR-only. TOR-only relevan
secara prinsip jika alat memang khusus Toraja, tetapi dengan
data terbatas **belum menunjukkan keuntungan** di C historis.

Untuk validasi berikutnya, kumpulkan data TOR tambahan
**Light, Medium, Dark**, terutama variasi Dark dan Medium,
dari batch dan bahan fisik independen; label roasting harus
diverifikasi. Sisihkan seluruh batch fisik baru yang benar-benar
belum pernah dipakai tuning, pengembangan fitur, maupun model
selection. Pertahankan 10 siklus untuk AI dan protokol 30 siklus
untuk pengambilan data bila menggunakan firmware receiver yang sesuai.

Artefak lokal (diabaikan Git):
\`private/svm10_3sensor_20261201/toraja_only_comparison/toraja_only_vs_global_results.json\`,
\`private/svm10_3sensor_20261201/toraja_only_comparison/toraja_only_vs_global_predictions.csv\`,
\`private/svm10_3sensor_20261201/toraja_only_comparison/toraja_only_tuned_nested_cv_results.json\`.

Skrip reproduksi:
\`scripts/compare_toraja_only_vs_global_svm10_20261203.py\`,
\`scripts/tune_toraja_only_svm10_grouped_20261203.py\`.
