# Tri-Hybrid Ridge10 — TOR dan MING

Snapshot kandidat eksperimen 9 Desember 2026. Branch `svm-kkr-10` dibuat atas permintaan operator; algoritma kandidat ini sebenarnya **Linear Ridge**, bukan SVM/KRR. Build ID: `tri-hybrid-ridge10-tor-ming-20261209`.

## Konfigurasi

- ATmega2560, inferensi lokal; tiga sensor TGS822, TGS2611, MQ8, masing-masing 15 fitur (45 total).
- Baseline median sampel 21–25; fitur absolut, delta, respons relatif, bentuk respons dan recovery; rata-rata siklus 2–10. StandardScaler dan Ridge (alpha 8).
- AI Test 10 siklus/300 sampel/5 menit; Take Data 30 siklus/900 sampel/15 menit; 25 s purge + 5 s collect. Semua 10 sensor direkam.
- WaveFix Nextion V7 dipertahankan: pDataRun ID 11 (4 channel), pTestRun ID 10. Tidak ada perubahan desain HMI.

## Build offline

Dari direktori ini: `pio run -e tri_ridge10`. Firmware keluaran `.pio/build/tri_ridge10/firmware.hex`. Model embedded berada di `src/kernel_ridge_model.h`; parameter Python di `mq8_candidate.joblib`. Untuk kompilasi tidak diperlukan dataset atau Raspberry Pi.

`receiver/` berisi snapshot receiver yang telah lulus simulasi di Raspberry Pi. Modul ini memerlukan runtime RF30 yang sudah ada (termasuk `rf30_pi_result_bridge` dan `roast_rf30_pi_inference`); bukan installer mandiri. Jangan mengganti layanan saat akuisisi berjalan.

## Bukti dan batas validasi

Training 115 rekaman TOR/MING; 108 konfigurasi dievaluasi. Seleksi lintas kelompok 17/22 (77,27%), balanced accuracy 76,79%, leave-date-out 16/22 (72,73%), nested validation prosedur seleksi 13/22 (59,09%), training fit 80/115 (69,57%). Replay tujuh sesi TOR terakhir dengan konfigurasi terpilih 5/7. Pemilihan kandidat menggunakan hasil perbandingan tersebut; bukan bukti akurasi independen produksi. Native Python/C++ 115/115 identik; simulator receiver lulus untuk lima build AI dan enam build Take Data. Build asal: RAM 4356 B, flash 39592 B. Kandidat belum diverifikasi fisik dan tidak otomatis di-flash lewat publikasi Git ini.

`benchmark.json` menyimpan metrik dan konfigurasi tanpa identitas rekaman terbaru; `native_parity.json` menyimpan hasil replay numerik. `research/` menyimpan skrip eksperimen asli dengan path relatif ke workspace ENOSE asal. Untuk reproduksi training penuh, diperlukan snapshot dataset lokal yang disebut pada skrip tersebut (tidak dipublikasikan dalam commit ini). Dataset mentah, backup EEPROM, cache build, executable dan konfigurasi akses perangkat tidak disertakan.

## Pengujian offline waveform (host C++)

`g++ -std=c++11 -Wall -Wextra -Werror -Itests/stub -Isrc tests/test_data_wave.cpp src/nextion_transport.cpp -o wave_test.exe`

Jalankan `wave_test.exe` pada Windows. Tidak membutuhkan koneksi alat.
