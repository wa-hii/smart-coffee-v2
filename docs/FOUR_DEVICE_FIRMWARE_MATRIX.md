# Konfigurasi empat alat Smart Coffee E-Nose

**Keputusan arsitektur (29 November 2026):** empat alat fisik dibagi
menjadi **dua alat inferensi melalui Raspberry Pi 5** dan **dua alat
inferensi langsung pada ATmega2560**. Profil firmware disimpan di
**branch Git terpisah** agar keduanya tidak saling menimpa.

| Slot alat | Jalur inferensi | Branch sumber | Keluaran |
|---|---|---|---|
| PI-01 | ATmega2560 + Raspberry Pi 5 | `firmware/pi5-rf500` | RF500 di Pi → Nextion |
| PI-02 | ATmega2560 + Raspberry Pi 5 | `firmware/pi5-rf500` | RF500 di Pi → Nextion |
| AVR-01 | ATmega2560 saja | `firmware/atmega2560-svm30` | SVM RBF embedded → Nextion |
| AVR-02 | ATmega2560 saja | `firmware/atmega2560-svm30` | SVM RBF embedded → Nextion |

**Slot PI/AVR di atas adalah penamaan konfigurasi, bukan identitas
perangkat fisik yang telah dicocokkan.** Tuliskan nomor seri FT232RL,
lokasi alat, MCU signature, model Nextion, PSU, dan hash firmware
masing-masing alat sebelum deployment. COM Windows dan ttyUSB Linux
bersifat dinamis; gunakan USB serial number sebagai identitas.

**Update 29 November 2026:** salah satu PCB embedded telah
di-flash dan di-verify di **COM11 / FT232RL A10KNJBLA** dengan
firmware SVM30 standalone (50.006 byte), backup Flash/EEPROM
terverifikasi. Identitas ini **belum otomatis ditetapkan**
sebagai slot AVR-01 atau AVR-02, dan pengujian fisik Nextion
serta ADC pada PCB tersebut masih PENDING. Rincian di
`docs/reports/2026-11-29_COM11_SVM30_STANDALONE_FLASH_VERIFIED.md`.

**Update kedua 29 November 2026:** PCB terpisah
**COM3 / FT232RL A10KN6X9A** juga berhasil di-flash
dengan image SVM30 embedded yang identik (50.006 byte),
diverifikasi via readback dan EEPROM dipastikan tidak
berubah. Dua perangkat fisik kini telah memiliki
firmware embedded; slot AVR-01/AVR-02 masih menunggu
pelabelan fisik dari operator. Kedua alat **belum
terverifikasi AI Test E2E** pada sesi deployment ini.
Laporan:
`docs/reports/2026-11-29_COM3_SVM30_STANDALONE_FLASH_VERIFIED.md`.

**Update 30 November 2026:** Integrasi Nextion V7 dan
SVM30 standalone selesai pada level source/build dan QA
simulasi. Paket .HMI/.tft/HEX baru tersimpan privat di
`D:\ENOSE\svm30\private\nextion_v7_svm30_release_20261130`.
**Belum ada flash firmware V7 revisi ke COM3/COM11
atau upload TFT ke Nextion fisik.** Firmware pada
kedua PCB tetap versi standalone yang berhasil
di-flash pada 29 November. Laporan:
`docs/reports/2026-11-30_NEXTION_V7_SVM30_INTEGRATION_QA.md`.

## Cabang dan tanggung jawab

**Pembaruan 30 November 2026:** COM3 / A10KN6X9A
telah di-flash firmware **SVM30–V7 baru**
dan lulus Flash verify, pemeriksaan EEPROM,
boot `FW_HELLO` build ID V7 dan ADS1115 4/4.
**COM11 masih menjalankan firmware SVM30 lama.**
HMI/TFT V7 fisik belum di-upload, dan
gangguan kelistrikan COM3 belum diperiksa
secara langsung. Laporan:
`docs/reports/2026-11-30_COM3_SVM30_V7_FLASH_AND_BOOT_VERIFIED.md`.

- `firmware/pi5-rf500`: dibekukan pertama kali dari
  `origin/wahyu` pada saat pemisahan; berisi host-side listener,
  protokol RF30, model RF500 pada Pi, dan firmware ATmega yang
  mengirimkan data ke host. **Bukan** profil inferensi embedded.
- `firmware/atmega2560-svm30`: diturunkan langsung dari
  `backup/atmega-svm30-standalone-20261112` pada commit
  `7db96db0`. Firmware melakukan akuisisi 900 sampel,
  mengekstraksi 30 fitur, dan menghitung SVM RBF 125 support
  vector sepenuhnya pada ATmega. **Tidak perlu Raspberry Pi**.
- `backup/atmega-svm30-standalone-20261112` adalah **cadangan historis**;
  jangan dipakai sebagai tempat pengembangan atau dihapus.
- `wahyu` tetap sebagai branch pengembangan/riset umum dan
  **tidak di-checkout/reset** untuk mengubah profil perangkat.

Kedua jalur memakai Nextion sebagai HMI tetapi mempunyai kontrak
inferensi berbeda. Hindari merge otomatis perubahan host RF500
ke firmware AVR standalone atau sebaliknya tanpa tes regresi.

## Perbedaan operasional

| Aspek | Raspberry Pi (2 unit) | Embedded AVR (2 unit) |
|---|---|---|
| Model | RF500 di Raspberry Pi | SVM RBF di ATmega2560 |
| Sensor | 10 kanal ADC gas | 10 kanal ADC, 4 sensor dipakai model |
| Jadwal | 30 × (25s purge + 5s collect) | 30 × (25s purge + 5s collect) |
| Inferensi | Host Python | Firmware C++ / PROGMEM |
| File CSV Take Data | Disimpan oleh listener Pi jika lengkap | Tidak disimpan dalam profil standalone |
| Output roast | Light / Medium / Dark | Light / Medium / Dark |
| Origin/confidence | Tidak boleh mengklaim jika belum tersedia | N/A |
| Internet/Pi untuk prediksi | Butuh Pi aktif, bukan internet | Tidak dibutuhkan |

**Model tidak boleh dianggap pasti akurat pada empat hardware
berbeda.** Kalibrasi sensor, nilai baseline, pemanasan, aliran udara
dan variasi karakteristik perangkat harus diuji per alat.
EEPROM/kalibrasi masing-masing ATmega **jangan disalin silang**
tanpa prosedur validasi. Sebelum flash: backup Flash + EEPROM,
cek identitas FTDI yang dituju, validasi sensor serta keselamatan
aktuator; flash memerlukan izin eksplisit terpisah.

## Batas bukti

- SVM embedded pernah ter-flash dan mengeluarkan prediksi di
  Nextion **pada satu alat COM5**, kemudian telah di-flash
  serta diverifikasi pada PCB berbeda **COM11**.
  Uji fisik COM5 L-TOR menghasilkan
  DARK (salah), kemudian LIGHT (benar). Ini membuktikan jalur
  inferensi berjalan, **bukan validasi akurasi/repeatability**,
  tetapi tidak membuktikan akurasi hasil fisik pada COM11.
- Perangkat lama COM3 / FT232RL A10KN6X9 pernah mengalami
  USB disconnect berkala saat pergantian fase. Jangan
  menganggap penggunaan firmware standalone memperbaiki
  masalah tegangan, ground, atau driver valve fisik.
  Setelah deployment standalone, jangan menghubungkan
  COM3 ke Pi dan mengharapkan listener RF500 dapat
  mengendalikan firmware tersebut tanpa reflash RF30.
- Penetapan dua serial USB untuk PI-01/PI-02 dan dua untuk
  AVR-01/AVR-02 **belum diberikan operator**.

Rujukan: `docs/EMBEDDED_SVM30_BUILD_AND_PRESERVATION.md` serta
`docs/reports/2026-11-11_B6_LIGHT_TO_DARK_CLASSIFICATION_INCIDENT.md`.
