# Firmware khusus ATmega2560: SVM30 standalone (dua alat)

**Branch:** `firmware/atmega2560-svm30`

**Update 30 November:** firmware SVM30 dengan grafik
4 sensor Nextion V7 selesai dibuild dan lulus QA
simulasi. Rilis versi V7 **belum di-flash**
ke kedua ATmega, dan tidak menggantikan
HEX standalone historis. Lihat
`docs/reports/2026-11-30_NEXTION_V7_SVM30_INTEGRATION_QA.md`.

**Update 29 November:** firmware dengan hash HEX yang sama
telah berhasil di-flash, diverifikasi ulang, dan dibuktikan
mempertahankan EEPROM pada PCB **COM11 / A10KNJBLA**.
Dokumen bukti: `docs/reports/2026-11-29_COM11_SVM30_STANDALONE_FLASH_VERIFIED.md`.
Klaim lama bahwa belum ada perangkat lain yang di-flash
harus dibaca sebagai status sebelum deployment COM11 ini.

**Update berikutnya 29 November:** PCB **COM3 / A10KN6X9A**
juga berhasil build/flash/verify firmware SVM30 dengan
checksum sama; backup Flash/EEPROM disimpan terpisah
dan hash EEPROM sebelum/sesudah identik.
Rincian:
`docs/reports/2026-11-29_COM3_SVM30_STANDALONE_FLASH_VERIFIED.md`.

**Checkout terpisah lokal:** `D:\ENOSE\svm30`

**Asal teruji:** backup `7db96db0`, commit implementasi
`e8d367e9`, flashing fisik COM5 `6b594251`.
Rangkaian kode ini melakukan **prediksi roast pada MCU**, bukan
RF500 di Raspberry Pi.

## Artefak privat disimpan lokal

File berikut tersedia pada `D:\ENOSE\svm30\private\`,
disalin tanpa mengubah sumber asalnya dan SHA256 hasil
penyalinan diverifikasi:

| File | Isi |
|---|---|
| `embedded_svm30_model.h` | Koefisien, mean/scale, 125 support vector dalam PROGMEM |
| `embedded_svm30_manifest.json` | Asal model, urutan 30 fitur dan informasi model |
| `svm30_standalone_firmware.hex` | HEX build standalone yang telah diverifikasi |
| `svm30_standalone_firmware_manifest.json` | Provenance HEX saat dibuat |
| `svm30_golden_full199_sklearn172.json` | Gold reference offline 199 rekaman |

Artefak ini **sengaja di-ignore Git**, tidak dikirim ke
GitHub publik. Backup lokal bukan jaminan kehilangan-disk;
pengguna tetap memerlukan backup pribadi tambahan yang aman.
`final_svm.joblib` (model training asli) **tidak ditemukan**
pada checkout yang diperiksa; parameter yang cukup untuk
**compile inference firmware** tersedia di header privat,
tetapi retraining memerlukan sumber model/data tersendiri.

## Checksum pinned

- Header: `3c4589bb6d5b95b8eb20892adfebc45728d28f7abe00041a90baf0893851426b`.
- Firmware HEX: `6d6b45f0bfcfda0c14b9cd6de1e9a32479e92ab3ee1cccd8e69dce3d530eeba2`.
- Asal `final_svm.joblib` menurut manifest:
  `d71e74a037860b0c7d7da241c448dcda65a2b736c343577a62307baed3cb1e33`.

Sebelum build, periksa header privat dan model dengan
`python scripts/verify_embedded_standalone_package.py`.

## Build aman (tanpa upload)

Di direktori checkout standalone:

```powershell
cd D:\ENOSE\svm30
python scripts/verify_embedded_standalone_package.py
python scripts/test_svm30_standalone_contract.py
pio run -c scripts/platformio_svm30_standalone.ini -e svm30_standalone
```

Profil build mengaktifkan:

- `ENABLE_AVR_SVM30=1`
- `SMART_COFFEE_STANDALONE_SVM30=1`
- `ENABLE_PI_RF30_RETURN=0`

**Jangan menggunakan `pio run -t upload`** hanya karena
build berhasil. Setiap AVR-01/AVR-02 memerlukan pemilihan
port/FTDI, backup Flash/EEPROM, pengecekan PSU, Nextion,
ADC dan izin flash khusus. **Firmware HEX yang disalin
adalah artefak historis**; manifest saat kompilasi berkata
`COMPILE_ONLY_NOT_FLASHED`, sedangkan log terpisah
`2026-11-11_B6_COM5_SVM30_FLASH_VERIFIED.md`
membuktikan SHA HEX sama pernah di-flash ke COM5.

## Bukti keberhasilan dan batasnya

- COM5 (FT232RL A10KMM3SA): 50.006 byte Flash ditulis
  dan diverifikasi dengan AVRDUDE.
- Akumulator 30 fitur / 900 sampel, SVM RBF 125 SV.
- Dua tes fisik L-TOR: prediksi pertama DARK (salah),
  prediksi kedua LIGHT (benar). Origin/confidence N/A.
- 199/199 kelas native C++ cocok dengan scikit-learn
  dalam uji offline, **bukan** 199/199 prediksi label kopi benar.
- Tidak ada validasi keseluruhan ketepatan dua alat
  standalone, tidak ada flashing ke AVR-01/AVR-02
  dalam pekerjaan pemisahan branch ini.
