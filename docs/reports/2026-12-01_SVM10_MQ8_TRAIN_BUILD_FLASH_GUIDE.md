# Panduan SVM10 + MQ8: training, build, dan flash ATmega2560

**Tanggal:** 1 Desember 2026

**Status:** Training berhasil, *build* firmware berhasil, C++ parity berhasil.
**Belum di-flash ke COM3** dan **belum lolos gate validasi fisik/akurasi**.

## A. Perubahan yang dilakukan

- Algoritma: SVM RBF Light–Medium–Dark.
- Sensor training: **TGS822, TGS2602, TGS816, MQ8**.
- Kontrak input *asli* embedded: **30 fitur**, termasuk **6 fitur MQ8**.
- Total training: **179 CSV** = 156 A+B lama + 23 dari ZIP MING
  (Dark 59, Light 61, Medium 59).
- Untuk MING B07/B09/B10 berulang, tiap dua rekaman satu
  `sample_id+batch` mendapat bobot total 1.
- Setelan AI Test **tetap 10 siklus × 30 detik = 5 menit**.
- Firmware mengambil 300 sampel pertama dari tiap rekaman
  pada saat training (25 detik purging + 5 detik collecting).
- **Take Data secara konsep tetap 30 siklus (15 menit)**,
  tetapi menu Take Data **TIDAK TERSEDIA pada firmware
  standalone tanpa Raspberry Pi/penerima CSV**.
- Tidak ada pengubahan sensor fisik, label CSV,
  dataset lama, atau folder karantina C.

## B. Akurasi model baru (BELUM BAIK)

Pemilihan C/gamma hanya melalui LeaveOneGroupOut(origin)
9 fold di data lama A+B sebanyak 156. Saat MING diuji,
23 data MING tambahan tidak ikut fitting fold itu.

| Metode dengan 179 rekaman | SVM10 3 sensor tanpa MQ8 | SVM10 4 sensor dengan MQ8 |
|---|---:|---:|
| Fitur | 24 | **30** |
| Parameter | C=0,3, gamma=0,03 | C=0,3, gamma=0,03 |
| Balanced accuracy CV | 65,00% | **62,61%** |
| Macro-F1 CV | 65,12% | **63,15%** |
| Accuracy evaluasi C historis (72 file) | 43,06% | **41,67%** |
| SV | 154 | **155** |
| Recall Medium C historis | 24,14% | **17,24%** |

**Penting:** C sudah pernah diperiksa sebelumnya, bukan
holdout independen. Ini hanya indikasi. Penambahan MQ8
sejauh ini **tidak memperbaiki klasifikasi**; model
baru masih perlu baseline-correction, validasi label
roast, dan uji prospektif.

## C. Bukti implementasi dan build

- Model disimpan `private/svm10_mq8_20261201/
  svm10_four_sensor_MQ8_augmented179.joblib`.
- Parameter AVR privat disimpan
  `private/svm10_mq8_20261201/embedded_svm10_mq8_model.h`.
- Parameternya 30 fitur, **155 SV** dibagi
  [Dark 48, Light 48, Medium 59].
- Header berisi scaler, support vectors, dual coefficients
  dan intercept dalam **PROGMEM**; model `.joblib`
  **tidak** dimasukkan langsung ke mikrokontroler.
- Folder `private/svm10_mq8_20261201/` dilindungi
  oleh `.gitignore`. **Jangan commit model, header
  support vector, firmware privat, atau backup
  perangkat ke GitHub**.
- Adaptasi firmware ada di
  `src/embedded_svm30_classifier.cpp` dan `src/main.cpp`,
  dengan flag opt-in
  `SMART_COFFEE_SVM10_MQ8_RETRAINED=1`.
  Firmware legacy **tetap menggunakan model lama** jika flag
  ini tidak aktif.
- 251/251 prediksi pada native C++ float32 sesuai
  model Python; 23/23 end-to-end
  CSV raw → 300 ADC → fitur native C++ → prediksi sesuai.
  **Belum menjalankan emulator AVR/AVR fisik**.
- Build ID khusus
  `standalone-svm10-mq8-exp-20261201`
  ditemukan di citra firmware.
- Build sukses di PlatformIO ATmega2560:
  - Flash program 54.452 / 253.952 bytes (21,4%).
  - SRAM statis 4.237 / 8.192 bytes (51,7%).
  - **Puncak stack belum diukur; persentase RAM
    belum membuktikan aman di hardware**.
- File HEX diverifikasi tidak memasuki area bootloader;
  alamat terbesar `0xD4B3`, sementara batas
  aplikasi `0x3E000`.

## D. Langkah 1 — training dari data jika perlu ulang

Buka PowerShell di Windows dan masuk ke project penelitian:

`cd D:\ENOSE\svm30`

Validasi versi Python dan rekaman sumber MING sudah tersedia.
Kode training:

`python scripts/train_retrained_svm10_with_mq8_20261201.py`

**Peringatan:** skrip melindungi output dan menolak menimpa
hasil model sebelumnya. Hasil training penelitian ini
**sudah ada**, jadi **tidak perlu** menjalankannya lagi
untuk sekadar build/flash. Jika ingin bereksperimen ulang,
buat versi atau folder output baru, jangan menghapus artefak lama.

Output berada pada `D:\ENOSE\svm30\private\svm10_mq8_20261201`.

## E. Langkah 2 — compile/build firmware saja

Pada PowerShell di `D:\ENOSE\svm30`:

`pio run -c scripts/platformio_svm10_mq8_candidate.ini -e svm10_mq8_candidate`

Perintah di atas **hanya mengompilasi**.
Tidak mengakses alat COM3. Hasil HEX:

`.pio\build\svm10_mq8_candidate\firmware.hex`

Untuk artefak yang *dibekukan* dan diberi checksum:

`private\svm10_mq8_20261201\build_only_release_20261201\svm10_mq8_10cycle_ATmega2560_experimental_NOT_FLASHED.hex`

SHA-256 firmware yang berhasil diverifikasi:

`f53131c32f3cdb54a96122ade111c8e6c2d6d1c6d5c55f459e6331ef9dba40e5`.

Verifikasi sebelum mempertimbangkan upload:

`python scripts/verify_svm10_mq8_avr_candidate_20261201.py`

`python scripts/test_svm10_mq8_end_to_end_20261201.py`

`Get-FileHash .pio\build\svm10_mq8_candidate\firmware.hex -Algorithm SHA256`

Jika hash berbeda, **jangan upload** sampai asal
perbedaannya diketahui. Firmware itu bukan citra
yang telah diaudit di laporan ini.

## F. Langkah 3 — preflight sebelum flashing ke COM3

**Belum dilakukan.** Audit terakhir via
`serial.tools.list_ports` tidak menemukan port serial
terhubung. Jangan mengasumsikan COM3 selalu ATmega
yang sama; identitas port bisa berubah.

1. Hubungkan USB–FTDI ke board ATmega2560,
   periksa suplai dan kabel GND bersama,
   pastikan board bootloader aktif.
2. Hentikan semua Serial Monitor dan proses Python/Pi
   yang sedang memegang port.
3. Periksa port melalui:
   `python -m serial.tools.list_ports -v`.
4. Verifikasi target sesuai audit hardware:
   **FT232R VID:PID 0403:6001**,
   nomor seri yang diharapkan di COM3
   **A10KN6X9A**. Jika berbeda,
   **jangan flash**.
5. Pastikan LCD Nextion dan pompa/valve tidak sedang
   menjalankan AI Test, kondisi catu daya stabil,
   dan sampel aman untuk pengujian.
6. Pastikan firmaware yang hendak dipakai memenuhi
   syarat kelayakan: akurasi prospektif, AVR parity
   dan uji stack runtime. **Model saat ini belum
   memenuhi gate tersebut.**

## G. Langkah 4 — backup flash dan EEPROM lama

Wajib sebelum flashing apa pun.
Di PowerShell (folder proyek) buat folder backup unik:

`$b = "private\svm10_mq8_20261201\backup_before_flash_$(Get-Date -Format yyyyMMdd_HHmmss)"`

`New-Item -ItemType Directory -Path $b`

Tentukan AVRDUDE dari instalasi PlatformIO:

`$avrdude = "$env:USERPROFILE\.platformio\packages\tool-avrdude\avrdude.exe"`

`$cfg = "$env:USERPROFILE\.platformio\packages\tool-avrdude\avrdude.conf"`

Setelah perangkat dan serial FTDI dipastikan sesuai,
bacalah signature perangkat tanpa menulis flash:

`& $avrdude -C $cfg -p m2560 -c wiring -P COM3 -b 115200 -n -v`

Signature ATmega2560 yang diharapkan: **0x1e9801**.
Jika tidak sesuai, hentikan.

Baca Flash dan EEPROM sebagai berkas mentah. Gunakan
jalur absolute untuk menghindari salah lokasi:

`$flash = (Join-Path (Resolve-Path $b).Path "flash_before.bin")`

`$eeprom = (Join-Path (Resolve-Path $b).Path "eeprom_before.bin")`

`& $avrdude -C $cfg -p m2560 -c wiring -P COM3 -b 115200 -n -U "flash:r:$flash:r" -U "eeprom:r:$eeprom:r"`

`Get-FileHash $flash -Algorithm SHA256`

`Get-FileHash $eeprom -Algorithm SHA256`

**Jangan flash jika pembacaan backup gagal**.
Bootloader mungkin tidak mengizinkan pembacaan
seluruh bagian Flash atau membutuhkan prosedur
dump khusus; untuk backup penuh gunakan metode
terverifikasi dua kali atau ISP sesuai hardware.
Hasil satu pembacaan saja bukan bukti
pemulihan penuh sudah teruji.

## H. Langkah 5 — flash (HANYA SETELAH SEMUA GATE LOLOS)

Perintah ini **contoh prosedur manual**, belum dieksekusi:

`pio run -c scripts/platformio_svm10_mq8_candidate.ini -e svm10_mq8_candidate -t upload --upload-port COM3`

PlatformIO membangun ulang firmware bila diperlukan
dan mengupload lewat protokol bootloader ATmega2560.
Jalankan hanya sesudah identitas, backup, dan hash
terverifikasi; perhatikan apabila alat menggunakan
FTDI dengan prosedur reset khusus.

**Jangan menggunakan**
`pio run -t upload` tanpa konfigurasi dan environment
tersebut: itu dapat mengunggah **firmware default
yang berbeda**.

**Jangan menggunakan**
`scripts/com3_svm10_bench_guarded_deploy.py`
untuk kandidat baru: skrip tersebut
terkunci pada citra historis dan checksum lama.

Pilihan lain setelah semua gate lulus adalah flashing
citra HEX yang sudah dipin dengan AVRDUDE
serta verifikasi readback, tetapi harus
menggunakan uploader *guarded* yang secara khusus
memeriksa SHA, USB serial, signature, backup,
EEPROM, dan bootloader. Uploader itu belum
dibuat/disetujui untuk model baru ini.

## I. Langkah 6 — verifikasi fisik sesudah flash

1. Baca build ID pada `FW_HELLO` atau
   diagnostik serial di 115200 baud. Target:
   `standalone-svm10-mq8-exp-20261201`.
2. Periksa LCD Nextion v7 pada Serial2 9600:
   halaman Home, Test, TestRun, Result tampil
   dan tidak melompat/error.
3. Pastikan ADS1115 4/4, pembacaan 10 kanal valid,
   termasuk MQ8, serta kondisi purge/pompa
   aman sesuai SOP.
4. Jalankan AI Test 5 menit untuk kopi Light,
   Medium dan Dark dengan roasting fisik
   diketahui; catat nilai 10 siklus, prediksi,
   build ID, batch, origin, kondisi lingkungan.
5. Periksa error, SRAM/stack, responsivitas HMI,
   dan watchdog/reboot. Gunakan batch independen
   yang **tidak** menjadi data training.
6. Jika prediksi Medium/Dark masih salah atau
   HMI/pompa bermasalah, **kembali ke firmware
   lama** menggunakan backup yang valid.

Dalam firmware standalone ini tombol **Take Data
tetap nonaktif** karena tidak ada penerima/perekam
CSV. Jika butuh Take Data 15 menit, kembalikan
skema pengumpulan data menggunakan Raspberry Pi
dan layanan penyimpanannya; jangan menganggap
firmware model SVM otomatis menyimpan dataset.

## J. Status keputusan

- **Selesai:** training MQ8, export header privat,
  kompilasi AVR, verifikasi BOOTLOADER range,
  native model parity 251/251, end-to-end 23/23,
  penyalinan citra HEX checksum-pinned.
- **Belum dilakukan:** pemeriksaan COM3 yang aktif,
  backup fisik, upload AVR, pemantauan SRAM/stack fisik,
  uji akurasi prospektif, dan rollback fisik.
- **Alasan tidak di-flash:** balanced accuracy CV
  hanya 62,61%; C historis accuracy 41,67%,
  tidak melampaui model tiga sensor.
  COM3 juga tidak tersedia pada sesi audit.

Rekomendasi: pertahankan SVM10 lima menit
sebagai metode eksperimen; jangan mengklaim
peningkatan akurasi dari MQ8 sebelum audit
drift, baseline dan validasi sampel baru.
