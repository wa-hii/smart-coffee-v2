# COM11 — Upload SVM30 standalone ATmega2560 berhasil dan diverifikasi

**Tanggal:** 29 November 2026 WIB.
**Branch:** `firmware/atmega2560-svm30`.
**Perangkat:** PCB custom ATmega2560 dengan FT232RL onboard,
Windows `COM11`, VID:PID `0403:6001`, USB serial `A10KNJBLA`.
**Tujuan:** menggunakan SVM RBF pada ATmega, tanpa Raspberry Pi
sebagai host inferensi.

## Identitas dan persiapan

- Proyek checkout terpisah: `D:\ENOSE\svm30`.
- Firmware SVM30 dari backup `7db96db0` dengan manifest model
  privat SHA-pinned. Model: 30 fitur, 125 support vector, kernel
  RBF, 30 siklus × 30 s (900 sampel).
- `python scripts/verify_embedded_standalone_package.py`:
  **PASS**. Header dan HEX privat cocok checksum.
- `python scripts/test_svm30_standalone_contract.py`:
  **PASS** (tanpa Pi, storage, port serial, atau pengendalian valve).
- `pio run -c scripts/platformio_svm30_standalone.ini
  -e svm30_standalone`: **SUCCESS**.
- Ukuran program **50.006 byte Flash / 4.189 byte global SRAM**.
- HEX hasil build ulang identik dengan HEX historis yang
  pernah berhasil di-flash COM5:
  SHA256 `6d6b45f0bfcfda0c14b9cd6de1e9a32479e92ab3ee1cccd8e69dce3d530eeba2`.

## Preflight USB dan akses bootloader

- Windows hanya menunjukkan `COM11` FT232RL `A10KNJBLA`
  aktif. Port COM lainnya yang pernah dipakai untuk alat lain
  tidak disentuh.
- Receiver `lcd_acquisition_service.py` PID 24944 secara khusus
  terhubung ke serial FT232RL target; status `connected`
  (bukan acquisition), `data/raw/.incoming` kosong.
  Receiver dihentikan secara terarah dan tidak dijalankan ulang,
  sebab firmware standalone tidak membutuhkan host listener.
- AVRDUDE preflight no-write `wiring/115200`:
  **signature `0x1e9801`, exit 0**. Ini berbeda dari
  percobaan lama pada 13/17 November yang timeout. Penyebab
  perbedaan keberhasilan bootloader belum dipastikan.

## Backup sebelum perubahan

Semua bukti privat di `D:\ENOSE\svm30\private\com11_svm30_deployment\backup_20261129_203953\`.

- Dua pembacaan Flash dan EEPROM dengan AVRDUDE `-n`
  dan identitas MCU yang cocok: **PASS**.
- AVRDUDE mengembalikan prefix Flash **261.406 byte**
  (738 byte terakhir tidak muncul dalam file readback).
  Perintah terminal read-only `dump flash 0x3fd1e 738`
  membuktikan **738 byte terakhir = FF** secara fisik.
  Dua backup Flash direkonstruksi menjadi **262.144 byte**,
  diverifikasi panjang dan SHA256 identik.
- Dua backup EEPROM identik **4.096 byte**.
- SHA256 Flash asli:
  `35387f60ec097690425754d82b49edc728d1d27b383366b252629c8813851ffb`.
- SHA256 EEPROM asli:
  `36d3e8e1b08a70739aec7acc6882076a434a8818c7aa6f7439311064ecee5a18`.
- Backup dapat menjadi basis rollback tetapi **pemulihan fisik
  belum pernah dicoba**. Tidak ada klaim cadangan full ISP
  independen; pembacaan dilakukan melalui bootloader.

## Flash dan verifikasi

Skrip `scripts/com11_svm30_guarded_deploy.py`
mengunci `COM11` dan `A10KNJBLA`, checksum firmware/header,
status backup, dan range Intel HEX ke memori aplikasi.
Persetujuan upload SVM embedded untuk COM11 diberikan oleh
operator dalam permintaan percakapan.

| Tahap | Hasil |
|---|---|
| Bootloader / MCU signature | PASS `0x1e9801` |
| Backup dua kali Flash+EEPROM | PASS |
| Verifikasi suffix Flash fisik 738 FF | PASS |
| Tulis Flash 50.006 byte `-D -U flash:w:...` | **PASS** |
| Verifikasi Flash independen `-n -U flash:v:...` | **PASS** |
| EEPROM readback pasca-flash | **PASS, hash identik** |
| Menulis EEPROM, fuse, bootloader, TFT Nextion | **TIDAK** |
| Mengaktifkan valve atau memulai Take Data/AI Test | **TIDAK** |

Manifest privat berstatus
`SVM30_FLASH_WRITTEN_VERIFIED_EEPROM_PRESERVED`.
Skrip tidak mengaktifkan otomatis rollback jika ada error.

## Pemeriksaan pasca-upload dan batas verifikasi

- USB FT232RL `COM11 A10KNJBLA` tetap terdeteksi setelah flash.
- Pembacaan UART pasif selama 9 detik (tanpa TX):
  **0 byte**. Ini tidak memverifikasi boot/HMI fisik; pada
  firmware standalone tidak ada streaming sensor ke USB
  dan `FW_HELLO` dikirim saat boot, yang tidak dijamin
  tertangkap oleh pembukaan port tanpa DTR pulse.
- Belum ada observasi operator atas
  Nextion `pSplash → pHome → pTest → pTestRun → pResult`,
  sensor ADS1115 4/4, atau prediksi di PCB COM11 ini.
- Model yang sama pada COM5 dulu pernah mengeluarkan
  prediksi LIGHT dan DARK untuk L-TOR pada dua percobaan
  berbeda. Akurasi dan repeatability untuk PCB COM11
  **belum tervalidasi**.
- **Jangan** menjalankan 30 siklus jika ADC error,
  valve/suplai tidak aman, atau Nextion macet. Setelah
  operator memastikan hardware sehat, uji satu sesi
  supervisi L/M/D dan dokumentasikan hasil.

**Kesimpulan:** Permintaan **build, flash, upload, dan verify
firmware SVM30 embedded pada COM11 telah berhasil**.
Inferensi tidak memerlukan Raspberry Pi.
End-to-end AI Test fisik pada COM11 masih **PENDING**.
