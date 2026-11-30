# COM3 — SVM10 V7 build/preflight/backup PASS; flash BLOCKED

**Tanggal:** 30 November 2026 (WIB).
**Branch:** `firmware/atmega2560-svm10`.

## Pemeriksaan yang benar-benar selesai

- USB port `COM3`, FT232RL VID:PID `0403:6001`,
  serial `A10KN6X9A` cocok.
- Pembacaan serial pra-flash mengidentifikasi
  firmware lama `standalone-svm30-v7-20261130`,
  empat ADS1115 (4/4) dan peringatan kalibrasi
  sensor R0 belum tersedia.
- Tidak ada tanda akuisisi aktif pada cuplikan
  UART pasif 9 detik; tidak ada perintah
  untuk menggerakkan valve.
- COM3 terdeteksi stabil selama 20 kali
  polling enumerasi dalam sekitar 22 detik
  idle. Ini bukan verifikasi stabilitas
  ketika valve aktif.
- PlatformIO:
  `pio run -c scripts/platformio_svm10_v7.ini -e svm10_v7_candidate`
  **SUCCESS**, Flash 50.618 byte,
  SRAM global 4.237 byte.
- Native 10-siklus/300-sampel test **PASS**;
  regresi firmware 30-siklus **PASS**.
- Image HEX yang dipin:
  `ae1b9652e3bb75813b36b29416f0deb60e4905b78996a5751914fa6500be57c4`.
  Eksperimen ini masih memakai koefisien SVM
  asli yang dilatih dengan 30 siklus; bukan
  model 10-siklus tervalidasi secara fisik.

## Backup COM3 berhasil

Disimpan privat, tidak di-push ke Git:
`D:\ENOSE\svm30\private\com3_svm10_bench_deployment\backup_20261130_200952`.

- AVRDUDE signature: `0x1e9801` **PASS**.
- Dua pembacaan Flash dan EEPROM **PASS**;
  hash keduanya identik.
- Pemeriksaan 738 byte suffix Flash sebagai
  `0xFF`: **PASS**.
- Flash asli 262.144 byte, SHA256:
  `680bfe4fa39a3ede0950f5a4979d96606610b7cc6e31834da438e5f5ee09f59a`.
- EEPROM asli 4.096 byte, SHA256:
  `421df5f9fe52395b40b5dc90090eb0e7ba9f191c758ea87e551a1e01ba045402`.
- Status manifest:
  `DOUBLE_READ_FLASH_EEPROM_BACKUP_VERIFIED`.

## Flash belum dilakukan

Pemanggilan perintah **Flash** di konektor
ditolak oleh pemeriksaan keselamatan alat.
Tidak dilakukan pengulangan melalui jalur
alternatif untuk menghindari pemblokiran.

Pemeriksaan read-only sesudahnya:

- COM3 / `A10KN6X9A` tetap terdeteksi.
- Tidak ada proses AVRDUDE yang aktif.
- File `04_flash_svm30.log` dalam direktori
  backup terbaru **tidak ada**.
- File `postflash_eeprom_full.bin` **tidak ada**.
- Manifest tetap pada tahap backup selesai,
  bukan sukses penulisan / verifikasi.

Dengan demikian, **COM3 belum di-flash
dengan SVM10 dalam sesi ini**. Tidak ada
upload file TFT Nextion ataupun AI Test fisik.

Skrip gate khusus target COM3 dan image kandidat:
`scripts/com3_svm10_bench_guarded_deploy.py`
disimpan sebagai dokumentasi SOP; bukan
bukti atau otorisasi bahwa flash telah terjadi.

**Penting:** model kandidat SVM10 belum tervalidasi
untuk produksi. Sebelum pengujian fisik, risiko
USB disconnect ketika transisi valve/solenoid
perlu diperiksa pada rail suplai dan ground.
