# Plot seluruh CSV baseline E-Nose

Input: data/baseline (rekursif). 17 sesi, 1020 sampel, 12 kanal pengukuran, 37 PNG.

- 01_per_file_raw/: satu gambar 12 panel per CSV.
- 02_merge_semua/: overlay raw dan delta seluruh sesi.
- 03_merge_per_tanggal/: overlay raw per tanggal.
- 04_merge_per_sensor/: overlay raw dan delta per kanal.
- manifest.csv: sumber, checksum SHA-256, struktur, timing, status QC dan ID sesi.
- baseline_summary_per_channel.csv: statistik deskriptif per sesi dan kanal.
- summary.json: hasil pemeriksaan sumber dan output.

Indeks sampel sebagai sumbu X; delta = X(n) - X(1) pada masing-masing sesi. Tanpa smoothing, imputasi, interpolasi atau modifikasi CSV. Skala Y pada gambar individual mengikuti kisaran kanal masing-masing; sumbu Y overlay sama untuk tiap kanal. Tanggal dan jam berasal dari nama file. Identitas perangkat dan kualitas udara tidak terverifikasi: jangan menyimpulkan kalibrasi lintas alat hanya dari plot. Catatan QC sumber tidak diubah.

Reproduksi: python scripts/plot_baseline_all.py --input data/baseline --output <folder_baru>.

## Temuan pemeriksaan visual

Sesi S15 (`BASELINE_20261029_141508_82b79e3db70c.csv`): rata-rata TGS2611 28,05 ADC (27–29), TGS2620 116,12 ADC (109–123), dan TGS813 45,90 ADC (43–48). Ketiga kanal jauh lebih rendah dibandingkan sesi lain. Nilai asli tetap ditampilkan pada semua plot dan tidak dikoreksi atau dikeluarkan. Periksa identitas alat, sambungan sensor/ADC serta catatan pengukuran sebelum menggunakan sesi tersebut untuk kalibrasi atau analisis generalisasi. Kelengkapan 60 sampel bukan bukti kanal berfungsi normal.
