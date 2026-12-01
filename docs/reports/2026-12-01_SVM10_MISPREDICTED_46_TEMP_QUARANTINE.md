# Pemisahan sementara 46 file salah prediksi SVM10 (1 Desember 2026)

## Maksud pekerjaan

Atas permintaan pemilik data, file yang **salah diprediksi oleh model SVM10
retraining** disisihkan sementara dari folder aktif
`data/dataset sorting/c/kept/`. File **tidak dinyatakan rusak**
atau salah label. Tidak ada penghapusan data atau retraining model.

Model yang menghasilkan prediksi: SVM RBF (C=3, gamma=0.03),
dilatih menggunakan 156 file valid A+B setelah pelabelan M-TEM -> D-TEM.
Sumber daftar: 72 baris evaluasi C pada
`private/svm10_relabel_20261201/retrained_cv_selected_v1/holdout_c_predictions.csv`.

## Bukti pemindahan

File evaluasi C sebelum operasi: **72**.
Mismatched predictions: **46** (19 Dark, 27 Medium).
Prediksi benar yang dibiarkan: **26**.

Semua file dipindahkan tanpa modifikasi isi dan diverifikasi dengan SHA-256.
Pemeriksaan awal juga mencocokkan hasil prediksi dengan tabel fitur
yang dipin menggunakan SHA-256 pada eksperimen.

- Karantina di luar pohon dataset training:
  `D:\ENOSE\smart-coffee-v2-hardware\smart-coffee-v2-hardware\data\prediction_mismatch_quarantine_svm10_20261201`
- Manifest path, label, prediksi, SHA-256, dan status transaksi:
  `manifest.json` di folder karantina.
- Salinan backup privat:
  `D:\ENOSE\svm30\private\svm10_relabel_20261201\mispredicted_46_originals_backup`

Sesudah transaksi diverifikasi, jumlah folder `kept`:

| Kelompok | Sebelum | Sesudah |
|---|---:|---:|
| A | 64 | 64 |
| B | 96 (4 incomplete) | 96 (4 incomplete) |
| C | 72 | **26** |
| Total | **232** | **186** |

Total training valid **156** file A+B tetap utuh; empat
`INCOMPLETE` tetap tidak digunakan sebagai data training.
Total file valid secara struktur aktif setelah pemisahan
adalah **182** (156 A+B dan 26 C).

## Hal yang TIDAK berubah

- Koefisien atau parameter model SVM10 lama di COM3.
- Model retraining `.joblib` di folder privat.
- Konfigurasi AI Test 10 siklus, 5 menit.
- Sensor, EEPROM, Flash, dan LCD Nextion.
- File dalam `data/raw` dan seluruh nilai ADC asli.

Penting: karena ke-46 file semuanya berasal dari **evaluasi C**,
pengeluaran file tersebut **tidak dapat memperbaiki akurasi
model yang sudah dilatih pada A+B**.

## Risiko dan pemulihan

Pemilihan file evaluasi berdasarkan benar/salah prediksi menghasilkan
*selection bias*. Oleh sebab itu, **26 file C yang tersisa bukan
holdout independen** dan tidak boleh dijadikan bukti peningkatan akurasi.
Data yang salah prediksi juga bisa jadi justru mengungkap
drift sensor/ketidakseimbangan label. Semua dipertahankan utuh
untuk audit dan harus dipulihkan setelah analisis.

Skrip operasi dan pemulihan:
`scripts/quarantine_svm10_mispredicted_cohort_c_20261201.py`.

Pemulihan reversibel, setelah keadaan folder dipastikan aman,
melalui PowerShell di `D:\ENOSE\svm30`:

`python scripts/quarantine_svm10_mispredicted_cohort_c_20261201.py --restore`

Skrip tersebut memverifikasi seluruh SHA-256, menolak
menimpa file yang sudah ada, dan mengembalikan semua
46 CSV ke lokasi asalnya. Jangan gunakan cohort C hasil
seleksi model untuk mengklaim akurasi; lakukan uji
prospektif pada data baru.
