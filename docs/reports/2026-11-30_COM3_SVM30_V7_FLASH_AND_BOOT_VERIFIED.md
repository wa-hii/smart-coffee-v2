# COM3 — firmware Nextion V7 + SVM30 embedded upload terverifikasi

**Tanggal:** 30 November 2026, WIB.
**Branch:** `firmware/atmega2560-svm30`.
**Target:** COM3, FT232RL VID:PID 0403:6001,
USB serial `A10KN6X9A`, ATmega2560 signature `0x1e9801`.
COM11 dan Raspberry Pi RF500 tidak disentuh.

## Pemeriksaan perangkat sebelum flash

- Hanya COM3 yang aktif di Windows; receiver lain
  diarahkan ke FTDI serial COM11 dan tidak dihentikan.
- Boot UART awal menyebut
  `standalone-svm30-bench-20261111` dan
  ADS1115 **4/4** terdeteksi.
- Sensor **belum memiliki kalibrasi R0**,
  menurut pesan `Sensor belum dikalibrasi`.
- Profil model SVM RBF tetap 30 fitur, 125 support
  vector; 30 siklus x (25 detik purging + 5 detik
  collecting) = 900 data / 15 menit.
- Build V7 SUCCESS: **50.500 byte Flash,
  4.233 byte SRAM global**.
- SHA256 firmware HEX V7 yang di-upload:
  `73bc806f416e8902bb4e7f91a5f60b8ef44b295f5668f0e9566aa3e4d07c47d5`.

## Backup khusus COM3

Folder (privat, diabaikan Git):
`D:\ENOSE\svm30\private\com3_svm30_v7_deployment\backup_20261130_144641`

- Dua kali baca Flash dan EEPROM via bootloader
  AVRDUDE: **PASS**, SHA256 identik.
- 738 byte akhir Flash yang tidak ikut keluar
  dalam dump AVRDUDE telah diperiksa langsung
  melalui dump terminal dan semuanya `0xFF`.
- Backup Flash utuh **262.144 byte**,
  backup EEPROM **4.096 byte**.
- SHA256 Flash sebelum upload:
  `9d927ccafd643a4904e1306f56bef8954ddfa951c821b631b0c0377e86ddfea8`.
- SHA256 EEPROM sebelum upload:
  `421df5f9fe52395b40b5dc90090eb0e7ba9f191c758ea87e551a1e01ba045402`.
- Backup COM3 sebelumnya dari 29 November
  disimpan tanpa ditimpa; backup COM11 terpisah.

## Hasil flash dan verifikasi

Skrip `scripts/com3_svm30_v7_guarded_deploy.py`
mengunci COM3/serial FT232RL, MCU signature,
manifest dan checksum firmware/model privat,
ukuran/range Intel HEX, serta approval khusus.

| Tahap AVRDUDE | Hasil |
|---|---|
| `04_flash_svm30` | PASS |
| `05_flash_independent_verify` | PASS |
| `06_eeprom_readback` | PASS |
| Hash EEPROM sebelum/sesudah | **IDENTIK** |
| Manifest | `SVM30_FLASH_WRITTEN_VERIFIED_EEPROM_PRESERVED` |

Tidak ada perintah menulis EEPROM, fuses,
bootloader atau TFT Nextion. Tidak ada
aktivasi solenoid, pompa, atau AI Test.

## Boot sesudah upload

- Pembacaan pasif 10 detik pertama tidak
  menangkap pesan awal startup.
- Satu pulse **DTR reset** terkontrol
  tanpa UART TX dilakukan pada COM3.
- Firmware mengirim `FW_HELLO` dengan build ID
  **`standalone-svm30-v7-20261130`**.
- Serial2 tetap 9600 dan ADS1115
  kembali dilaporkan **4/4**.
- Peringatan kalibrasi R0 masih ada;
  EEPROM memang sengaja dipertahankan.
- Pemantauan enumerasi FT232RL COM3 selama
  **35 detik idle**: 18 pemeriksaan, tidak
  ada hilangnya COM3/nomor seri USB. Ini
  **tidak membuktikan kestabilan USB saat valve ON**.

## Batas validasi

Ini membuktikan **build, upload, Flash verify,
EEPROM preserved, boot MCU, dan inisialisasi
keempat ADC**, bukan validasi kelistrikan
selama aktuator ON atau akurasi klasifikasi.
TFT V7 untuk NX4827T043_011 **belum di-upload
ke LCD fisik**; tipe LCD perlu dicocokkan.
Masalah lama USB disconnect COM3 pada perpindahan
purging ke collecting **belum terbukti selesai**.
Uji 15 menit tetap pending sampai suplai/ground,
L293DD, dan valve aman secara fisik.
