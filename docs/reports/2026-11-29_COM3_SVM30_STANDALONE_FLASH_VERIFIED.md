# COM3 — Firmware SVM30 embedded langsung ATmega2560 berhasil di-flash

**Tanggal:** 29 November 2026 WIB.
**Branch:** `firmware/atmega2560-svm30`.
**Target:** PCB custom E-Nose dengan ATmega2560, FT232RL
Windows COM3, VID:PID `0403:6001`, serial USB
`A10KN6X9A` (identitas Linux sebelumnya `A10KN6X9`).
**Profil:** Embedded SVM RBF, 30 fitur/125 support vector,
tanpa Raspberry Pi untuk inferensi.

## Hasil build dan identifikasi

- Checkout terpisah `D:\ENOSE\svm30` tetap pada
  branch standalone; branch Pi dan COM11 tidak diubah.
- `python scripts/verify_embedded_standalone_package.py`
  **PASS**, header model privat dan HEX SHA-pinned tersedia.
- `python scripts/test_svm30_standalone_contract.py`
  **PASS**. Model menghasilkan label roast dari 30 siklus
  (25s purging, 5s collecting per siklus) di MCU.
- `pio run -c scripts/platformio_svm30_standalone.ini
  -e svm30_standalone`: **SUCCESS**, program Flash
  **50.006 byte**, SRAM global **4.189 byte**.
- SHA256 firmware HEX:
  `6d6b45f0bfcfda0c14b9cd6de1e9a32479e92ab3ee1cccd8e69dce3d530eeba2`
  (identik dengan build historis COM5 dan yang sudah
  dipasang di COM11).
- Windows pada pemeriksaan sebelum dan sesudah
  hanya menunjukkan FT232RL `COM3` serial `A10KN6X9A`
  sebagai port aktif. Tidak ditemukan proses Python,
  AVRDUDE, atau serial monitor yang memakai COM3.
- AVRDUDE read-only (`-p m2560 -c wiring -P COM3
  -b 115200 -n -v`): **PASS** signature `0x1e9801`.

## Backup asli COM3 sebelum flashing

Folder privat (di-ignore dari GitHub):
`D:\ENOSE\svm30\private\com3_svm30_deployment\backup_20261129_205230\`.

- Dua pembacaan Flash dan EEPROM dengan identitas
  MCU yang benar: **PASS**; SHA256 keduanya cocok.
- AVRDUDE mengembalikan **261.406 byte** Flash asli.
  **738 byte terakhir** benar-benar diperiksa melalui
  dump terminal AVRDUDE dan dinyatakan **0xFF**,
  baru kemudian direkonstruksi menjadi 262.144 byte.
- EEPROM asli: dua pembacaan **4.096 byte** identik.
- SHA256 Flash asli:
  `3556ea212cf93e132e92dac4f474fb558aa81b5a26b7d83ba478aa2ca85fbb6b`.
- SHA256 EEPROM asli:
  `421df5f9fe52395b40b5dc90090eb0e7ba9f191c758ea87e551a1e01ba045402`.
- Backup melalui bootloader, bukan backup ISP
  independen; pemulihan fisik belum diuji.
  **Jangan menggunakan backup COM11 untuk COM3.**

## Upload, verifikasi dan perlindungan data

Skrip `scripts/com3_svm30_guarded_deploy.py` hanya
memilih `COM3 A10KN6X9A`, memeriksa checksum HEX dan
header, batas address aplikasi (tidak menyentuh bootloader),
backup yang telah diverifikasi, serta persetujuan khusus
upload. Skrip menggunakan prosedur backup dan flash yang
sama dengan COM11, namun output dan folder backup terpisah.

| Pemeriksaan | Hasil |
|---|---|
| Target COM3 dengan FTDI serial cocok | PASS |
| MCU signature | PASS `0x1e9801` |
| Backup dua pembacaan / suffix FF | PASS |
| AVRDUDE tulis Flash 50.006 byte | **PASS** |
| AVRDUDE verifikasi Flash terpisah | **PASS** |
| Readback EEPROM pasca-upload | **PASS** |
| Hash EEPROM sebelum / sesudah | **IDENTIK** |
| COM3 terdeteksi lagi di Windows | PASS |
| Perintah penulisan EEPROM/fuse/bootloader/HMI | **TIDAK** |
| Perintah operasi valve / pompa / AI Test | **TIDAK** |

Manifest privat akhirnya berstatus:
`SVM30_FLASH_WRITTEN_VERIFIED_EEPROM_PRESERVED`.

## Batas verifikasi dan SOP berikutnya

- **Sukses terverifikasi:** source standalone, image
  SHA-pinned, MCU target, backup, Flash write, Flash
  readback/verify dan EEPROM tetap identik.
- **Belum diuji secara fisik pada COM3:** urutan
  Nextion `pSplash → pHome → pTest → pTestRun → pResult`,
  deteksi 4/4 ADS1115, kesehatan nilai 10 kanal ADC,
  aktuator, dan klasifikasi kopi Light/Medium/Dark.
- **Bahaya fisik yang belum diselesaikan:** pada
  pengujian COM3 sebelumnya ketika terhubung ke Pi,
  FT232RL terputus setiap pergantian sekitar 25 detik
  (purging ke collecting); indikasi gangguan
  supply/ground/solenoid driver, bukan model AI.
  Mengganti firmware tidak memperbaiki kondisi
  hardware tersebut. Jangan menjalankan AI Test
  sebelum rail daya, valve, driver dan ground
  dinyatakan aman; pengukuran fisik wajib.
- Dalam profil standalone, **CSV Take Data tidak
  disimpan ke Raspberry Pi**; hasil roast ditampilkan
  langsung ke Nextion dan origin/confidence tetap N/A.
- Jika perangkat COM3 perlu kembali beroperasi dengan
  Raspberry Pi RF500, firmware RF30 versi Pi harus
  diprogram kembali melalui SOP dan verifikasi
  perangkat sendiri. Jangan menghubungkan Pi dengan
  harapan AI RF500 otomatis aktif pada firmware
  standalone ini.

**Keputusan akhir: BUILD / FLASH / UPLOAD / VERIFY COM3
PASS, E2E AI TEST COM3 PENDING.**
