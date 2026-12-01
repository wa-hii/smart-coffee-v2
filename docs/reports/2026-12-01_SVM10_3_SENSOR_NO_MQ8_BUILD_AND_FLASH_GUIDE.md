# Smart Coffee E-Nose: SVM10 tiga sensor tanpa MQ8 — build dan flash ATmega2560

**Tanggal:** 1 Desember 2026

**Status:** Model tanpa MQ8 telah dipilih dari model training 179 data
yang sudah tersedia, diekspor ke C++, diuji paritas native, dan
berhasil di-*build* menjadi citra HEX untuk ATmega2560.
**Belum ada flashing ke COM4 dan belum lolos uji performa fisik.**

## 1. Arsitektur dan parameter

| Elemen | Status / nilai |
|---|---|
| MCU | ATmega2560 |
| Algoritma | SVM RBF multikelas Light/Medium/Dark |
| Sensor yang menjadi input model AI | **TGS822, TGS2602, TGS816** |
| MQ8 untuk model AI | **Tidak digunakan sama sekali** |
| Akuisisi ADC fisik | 10 kanal seperti sebelumnya, termasuk MQ8 bila terpasang |
| Protokol tiap siklus | 25 detik purging, 5 detik collecting |
| AI Test | **10 siklus = 300 detik = 5 menit** |
| Take Data (skema akuisisi) | 30 siklus = 15 menit |
| Input SVM | **24 fitur** hasil 10 siklus |
| Ekstraktor data mentah | Masih menghasilkan 30 nilai, namun indeks enam fitur MQ8 **dibuang saat inferensi SVM** |
| SVM | C=0,3, gamma=0,03 |
| Support vectors | **154 = Dark 48, Light 47, Medium 59** |
| Training | 156 rekaman A+B lama + 23 rekaman ZIP MING = **179** |
| Status firmware | Build-only, tidak di-flash |

Penting: sensor MQ8 tidak perlu dilepas dari rangkaian.
Firmware masih boleh memonitor ADC MQ8, tetapi enam
fitur turunan MQ8 tidak menjadi input SVM.

Model yang digunakan kembali adalah model *yang benar-benar
telah dilatih sebelumnya*:

`private/svm10_relabel_20261201/new_ming_20261127_training_3s/SVM_10cycles_3s.joblib`.

Tidak ada perubahan atau penghapusan dataset asli.

## 2. Akurasi dan batas penelitian

Model 3 sensor ini sudah tersedia dari training sebelumnya:

| Evaluasi | Nilai |
|---|---:|
| Balanced accuracy 9-fold CV berdasarkan origin pada 156 rekaman lama | **65,00%** |
| Macro F1 CV | 65,12% |
| Accuracy pada C historis 72 rekaman | **43,06% (31/72)** |
| Recall Medium pada C historis | 24,14% |

Kohort C historis sudah pernah diperiksa berulang kali
dan **bukan** holdout independen baru. Nilai ini
belum layak untuk menyatakan alat siap digunakan
sebagai penentu roasting yang andal.

## 3. Perubahan sumber program

File sumber yang disiapkan:

- `scripts/export_svm10_3sensor_for_avr_20261201.py`:
  ekspor model Python 24 fitur ke tabel parameter C++
  dalam PROGMEM.
- `src/embedded_svm30_classifier.cpp`:
  flag model baru `SMART_COFFEE_SVM10_3S_RETRAINED=1`
  menyeleksi 24 indeks fitur non-MQ8.
- `src/main.cpp`:
  build ID baru `standalone-svm10-3s-no-mq8-20261201`.
- `scripts/platformio_svm10_3sensor_no_mq8.ini`:
  profil kompilasi terpisah agar firmware aktif lama
  dan kandidat MQ8 eksperimen lama tidak tertimpa.
- `scripts/test_svm10_3sensor_no_mq8_parity_20261201.py`:
  verifikasi paritas native C++ dan bukti
  bahwa perubahan enam nilai MQ8 tidak memengaruhi hasil.
- `scripts/package_svm10_3sensor_build_only_20261201.py`:
  membekukan HEX, checksum, build ID, dan bukti
  bahwa alamat tidak memasuki bootloader.

File header privat model berada pada:

`private/svm10_3sensor_20261201/embedded_svm10_3sensor_model.h`.

Header privat/model/firmware tidak dimasukkan ke Git
karena memuat parameter model turunan data.

## 4. Hasil uji yang sudah dilaksanakan

- **251/251** prediksi native C++ sama dengan scikit-learn
  pada fitur 10 siklus yang sama.
- Ketika **semua enam fitur MQ8 dipaksa menjadi 0**,
  **251/251 prediksi sama** dan semua pairwise
  decision score identik.
- Ketika **semua enam fitur MQ8 dipaksa menjadi
  200.000.000**, hasil juga **251/251 identik**.
- **23/23** rekaman ZIP MING berhasil dites ujung-ke-ujung:
  CSV 900 baris → 300 sampel pertama →
  fitur native C++ → hasil AI cocok dengan Python.
- Firmware ATmega2560 berhasil dikompilasi:
  - Flash program **50.664 byte dari 253.952** (20,0%).
  - SRAM statis **4.237 byte dari 8.192** (51,7%).
  - **Puncak stack belum diuji secara fisik.**
- Intel HEX paling tinggi menggunakan alamat
  **`0xC5E7`**, batas awal area bootloader
  **`0x3E000`**.
- Pemeriksaan serial pada mesin pengembangan
  tidak menemukan port COM mana pun saat proses ini.

## 5. PowerShell — langkah build tanpa flashing

Buka PowerShell:

`cd D:\ENOSE\svm30`

Lihat berkas hasil ekspor yang telah dibuat:

`Get-ChildItem .\private\svm10_3sensor_20261201\`

**Tidak perlu melatih ulang model**, karena model
SVM10 tiga sensor sudah dilatih dan diaudit.
Jika ingin mereproduksi dari awal pada folder kerja baru,
gunakan skrip ekspor yang ada; skrip ekspor ini
**menolak overwrite** untuk menjaga hasil lama.

Perintah build:

`pio run -c scripts/platformio_svm10_3sensor_no_mq8.ini -e svm10_3sensor_no_mq8`

Build menghasilkan:

`.pio\build\svm10_3sensor_no_mq8\firmware.hex`

File build yang sudah dibekukan dan dilindungi dari
ketidaksengajaan:

`private\svm10_3sensor_20261201\build_only_release_20261201\svm10_3sensor_no_mq8_ATmega2560_EXPERIMENTAL_NOT_FLASHED.hex`

**SHA-256 versi yang sudah diuji**:

`11686315b92f2431b5e17828ebd475fc80e0a4e468a35c715480b625dfd797e7`

Periksa:

`Get-FileHash .\.pio\build\svm10_3sensor_no_mq8\firmware.hex -Algorithm SHA256`

Jika hash tidak cocok, **jangan flash** sebelum
menyelidiki perbedaan isi firmware.

Verifikasi skema fitur dan model di komputer:

`python scripts/test_svm10_3sensor_no_mq8_parity_20261201.py`

**Perintah build dan test tidak menggunakan COM4**.

## 6. PowerShell — pemeriksaan COM4 dan firmware lama

**Sebelum mencoba flash**, hubungkan USB-FTDI
ke alat secara aman dan pastikan pompa/valve
tidak sedang aktif. Tutup Serial Monitor dan
program receiver yang memakai port serial.

Lihat identitas port:

`python -m serial.tools.list_ports -v`

Pemeriksaan terbaru menunjukkan FTDI **COM4**,
VID:PID **0403:6001**, nomor seri **A10KMZQJA**.
Adapter COM3 sebelumnya bernomor seri **A10KN6X9A**,
berbeda dari COM4 saat ini. Pastikan secara fisik
COM4 terhubung ke ATmega2560 target sebelum mencoba akses.
Jangan mengandalkan nomor COM saja; periksa setiap kali.
Jika port tidak terlihat atau berbeda, hentikan.

AVRDUDE yang sudah diinstal bersama PlatformIO:

`$avrdude = "$env:USERPROFILE\.platformio\packages\tool-avrdude\avrdude.exe"`

`$cfg = "$env:USERPROFILE\.platformio\packages\tool-avrdude\avrdude.conf"`

Periksa signature MCU tanpa menulis program:

`& $avrdude -C $cfg -p m2560 -c wiring -P COM4 -b 115200 -n -v`

Signature ATmega2560 yang diharapkan adalah
**`0x1e9801`**. Tidak sesuai → hentikan.

## 7. PowerShell — backup Flash dan EEPROM, dua kali

**Wajib sebelum flash.** Baca dengan
bootloader yang cocok pada board.
Jangan lanjut jika salah satu pembacaan gagal.

`$dir = (New-Item -ItemType Directory -Path ("private\svm10_3sensor_20261201\backup_before_flash_" + (Get-Date -Format "yyyyMMdd_HHmmss"))).FullName`

`$flash1 = Join-Path $dir "flash_1.bin"`

`$flash2 = Join-Path $dir "flash_2.bin"`

`$eep1 = Join-Path $dir "eeprom_1.bin"`

`$eep2 = Join-Path $dir "eeprom_2.bin"`

Pembacaan pertama (tanpa flash):

`& $avrdude -C $cfg -p m2560 -c wiring -P COM4 -b 115200 -n -U ("flash:r:{0}:r" -f $flash1) -U ("eeprom:r:{0}:r" -f $eep1)`

Pembacaan kedua:

`& $avrdude -C $cfg -p m2560 -c wiring -P COM4 -b 115200 -n -U ("flash:r:{0}:r" -f $flash2) -U ("eeprom:r:{0}:r" -f $eep2)`

Bandingkan checksum:

`Get-FileHash $flash1,$flash2,$eep1,$eep2 -Algorithm SHA256`

Pasangan dua file Flash **harus identik**,
pasangan dua file EEPROM **harus identik**.
Jangan lanjut jika kosong, berbeda,
atau AVRDUDE melaporkan pembacaan gagal.

**Catatan penting:** bootloader bisa membatasi bagian
Flash yang dapat dibaca. Backup readback melalui
bootloader tidak selalu merupakan pemulihan
256 KB penuh. Pastikan firmware lama dalam format
HEX juga tersedia sebelum mencoba upload baru.

Firmware SVM10 eksperimen sebelumnya masih tersimpan:

`private\svm10_candidate\release_20261130\svm10_v7_candidate_atmega2560.hex`

SHA-256 yang diverifikasi:

`ae1b9652e3bb75813b36b29416f0deb60e4905b78996a5751914fa6500be57c4`.

Simpan salinan tambahan secara terpisah.

## 8. PowerShell — perintah flash setelah seluruh prasyarat dipenuhi

**BELUM DIJALANKAN.** Jalankan hanya jika perangkat
sudah terverifikasi, backup lengkap, sumber daya aman,
uji AVR stack sudah memadai, dan sampel referensi
roasting siap diuji secara terawasi.

`pio run -c scripts/platformio_svm10_3sensor_no_mq8.ini -e svm10_3sensor_no_mq8 -t upload --upload-port COM4`

Ini adalah perintah untuk profil **24 fitur tanpa MQ8**,
bukan profil lama dan bukan profil MQ8.
Uploader akan membangun ulang bila diperlukan.
Periksa hash build dan output upload/verify.

**Jangan menjalankan** `pio run -t upload`
tanpa profil spesifik karena berisiko mengunggah
firmware yang berbeda. Jangan menggunakan
`scripts/com3_svm10_bench_guarded_deploy.py`
untuk kandidat ini karena skrip tersebut
terikat ke firmware/HEX lama.

## 9. PowerShell — pemeriksaan sesudah flash

Buka monitor serial:

`pio device monitor -p COM4 -b 115200`

Periksa:

1. Build ID terbaca **`standalone-svm10-3s-no-mq8-20261201`**
   (bukan nama model MQ8 atau SVM30 lama).
2. LCD Nextion v7 di Serial2 9600 tampil dan
   menyelesaikan transisi pTestRun → pResult.
3. ADS1115 terdeteksi, kanal TGS822/TGS2602/TGS816
   valid, pompa dan valve berfungsi aman.
4. AI Test selesai setelah **10 × (25+5) detik**
   = **5 menit** (ditambah overhead UI/setup).
5. Coba kopi Light, Medium, dan Dark dengan
   label roasting fisik diketahui. Simpan prediksi,
   origin, batch, tanggal, suhu, kelembapan, serta
   model/build ID.
6. Monitor kestabilan stack/SRAM, reset,
   watchdog, dan kesesuaian hasil native.

**Firmware standalone ini tidak menyalakan penyimpanan
Take Data 30 siklus otomatis**. Pencatatan CSV
tetap membutuhkan firmware mode akuisisi
dan receiver Raspberry Pi/laptop yang sesuai.

## 10. Cara kembali ke firmware sebelumnya

Gunakan hanya firmware HEX lama yang checksum
dan identitas targetnya terverifikasi,
serta prosedur backup/rollback sesuai
bootloader board. Firmware lama dapat
diunggah menggunakan AVRDUDE/PlatformIO
secara terawasi. **Jangan menulis ulang EEPROM
atau memulihkan file Flash dump yang mungkin
parsial tanpa prosedur pemulihan tervalidasi.**

## Status akhir

**Selesai:** model 3 sensor 24 fitur, header privat,
mapping pengecualian MQ8, build AVR, 251/251
paritas prediksi, 251/251 invariansi MQ8 ekstrem,
23/23 end-to-end CSV, dan HEX versi tetap
dengan checksum.

**Belum:** konfirmasi identitas fisik board di COM4, signature MCU, backup fisik,
upload firmware ke ATmega2560, tes RAM/stack
fisik, dan validasi model pada data kopi
independen.

**Rekomendasi:** pertahankan model hanya sebagai
kandidat eksperimen. Accuracy C historis yang
masih 43,06% menunjukkan model belum layak
untuk pemakaian klasifikasi yang diandalkan.
