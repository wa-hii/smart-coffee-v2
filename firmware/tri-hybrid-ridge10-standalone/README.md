# Tri-Hybrid Ridge10 Standalone

Profil ATmega2560 tanpa Raspberry Pi/laptop untuk AI Test melalui LCD Nextion. Build ID `tri-hybrid-ridge10-standalone-20261209`. Bobot model identik dengan kandidat Tri-Hybrid Ridge10 pada direktori `firmware/tri-hybrid-ridge10`.

## Kontrak operasi

- TGS822, TGS2611, MQ8; 15 fitur per sensor, total 45 fitur. StandardScaler + Linear Ridge, kelas Light/Medium/Dark. Cakupan training TOR dan MING; bukan klasifikasi origin.
- Akuisisi AI Test 10 siklus (25 s purging + 5 s collecting), 300 frame, 5 menit; pembacaan 10 sensor, ekstraksi dari siklus 2–10.
- Inferensi di ATmega; tidak menunggu ACK atau hasil dari Raspberry Pi. LCD Nextion menampilkan kelas hasil. USB hanya diagnostik; kontrol akuisisi dari LCD.
- Take Data/penyimpanan CSV dan rekaman baseline manual dinonaktifkan; koreksi baseline per siklus tetap berjalan. Riwayat empat hasil terakhir di RAM bersifat sementara. Tidak menulis kalibrasi R0 ke EEPROM melalui UI.
- Pin, timing, driver sensor, model embedded, dan kontrak waveform AI dipertahankan.

## Build dan pengujian offline

Dari direktori profil ini: `pio run -e tri_ridge10_standalone`. Keluaran `.pio/build/tri_ridge10_standalone/firmware.hex`.

Build asal menggunakan RAM 4324 B (52,8%) dan flash 37112 B (14,6%). SHA-256 HEX `80cc8f97765e938a8c8319a55d85bf491f627231b112682761ebf290e3f5f9d9`. Prediksi native C++/Python cocok 115/115 pada replay dataset; data terputus ditolak. Ini bukan akurasi 100%, melainkan kesetaraan implementasi. Bobot model belum dilatih ulang khusus perangkat standalone.

`standalone_qa.json`, `native_parity.json`, dan `benchmark.json` menyimpan bukti software dan evaluasi eksperimen. Skrip training sumber tersedia pada profil induk. Dataset mentah, cadangan EEPROM, cache, executable dan konfigurasi akses perangkat tidak dipublikasikan.

Status: build dan verifikasi model offline lulus; uji fisik tanpa Raspberry Pi dan deployment COM11 belum terverifikasi. Publikasi Git tidak mengubah firmware perangkat.
