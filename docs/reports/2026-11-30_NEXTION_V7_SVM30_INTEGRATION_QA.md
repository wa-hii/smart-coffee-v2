# Integrasi Nextion V7 dengan SVM30 embedded ATmega2560 (30 Nov 2026)

## Tujuan dan batas

Target dua alat embedded: COM3 FT232RL A10KN6X9A dan COM11
FT232RL A10KNJBLA. SVM30 berjalan langsung di ATmega2560
tanpa Raspberry Pi. HMI V7 asli di checkout umum tidak
dimodifikasi; file V7 hanya disalin ke paket rilis privat.

**Tidak ada flashing firmware atau upload TFT fisik untuk
revisi V7 ini.** Kedua PCB masih menggunakan firmware SVM30
lama yang terverifikasi lewat AVRDUDE pada 29 November.
Tidak ada AI Test fisik baru; jangan menjalankan aktuator
sebelum gangguan USB/solenoid COM3 dinyatakan aman.

## Desain Nextion yang dikunci

Model LCD: NX4827T043_011 Basic, 480x272, 12 halaman.

- V7 HMI SHA256:
  `709cde6dce86b0d425c0072490d66abe29b8c61e3270bc522f7d81ab7b687e7e`
- V7 TFT SHA256:
  `75589f599893c5300fbedcd1e6f9e2395d004934d846d54c5bd4efb2b4b2e64e`
- Sumber V7 berada di
  `D:\ENOSE\smart-coffee-v2-hardware\smart-coffee-v2-hardware\nextion\NX4827T043_011\project\RoastSense_NX4827T043_011_WAVEFORM_RF30_V7.HMI`
  dan TFT terkait di subfolder `build`.
- Log compile Nextion Editor tersedia:
  **Compile Successful, 0 Errors, 0 Warnings**.
- Log simulator V7 awal memuat 25 kasus, dengan satu
  Cancel awal gagal. Uji koreksi terakhir tersimpan
  terpisah di `private/v7_cancel_qa.json` dengan
  `length_ok=true`.
- Pemeriksaan integrasi ini mereplay bukti simulator
  sebelumnya dan menjalankan **simulasi UART native
  yang baru**, bukan GUI Nextion Editor simulator baru.

## Integrasi fitur firmware standalone

| UI | Perilaku firmware |
|---|---|
| `pHome` | Navigasi normal; Take Data dan Calibration memberi alert nonaktif |
| `pTest` | `SVM30 LOCAL`, `LOCAL MCU`, status ADC READY/ERROR |
| `pTestRun` | `SVM30`, progress `jAI`, fase, ETA 15 menit |
| `pTestRun.s0` | 4 kanal SVM sensor, maks 1 titik/kanal/detik |
| `pResult.tRoast` | LIGHT / MEDIUM / DARK, N/A jika inferensi invalid |
| `pResult.mSave` | Alert bahwa tidak ada penyimpanan hasil ke CSV |
| `pHistory` | Maksimal empat prediksi sementara di RAM |
| `pSettings.tFw` | `SVM30-LOCAL`, Wi-Fi N/A |

Waveform `s0`: page 6, component ID 10, 4 kanal:
`ch0=TGS822`, `ch1=TGS2602`, `ch2=TGS816`, `ch3=MQ8`.
Keempatnya sesuai indeks sensor dalam
`embedded_svm30_features.h`. Untuk visualisasi saja,
ADC16 dijepit ke 0..32767 dan dibagi 128 menjadi
0..255. **SVM tetap menerima ADC mentah dan
koefisien/fitur lama tidak berubah.**

### Penjadwalan dan keamanan waktu

- Akuisisi tetap 1 Hz, 30 x (25s purging + 5s
  collecting) = 900 pembacaan ADC dalam 15 menit.
- `adsCallback()` hanya meng-cache 4 nilai
  visual (4 byte + mask). Tidak ada TX UART waveform
  di callback ADC.
- Callback UI 125 ms mengirim **maksimum satu
  instruksi kecil per slot** dengan pemeriksaan
  kapasitas FIFO sebelum menulis.
- Slot 0..3: `add 10,<channel>,<value>`;
  slot 4: `jAI`; slot 5/6: fase langkah 1/2;
  slot 7: ETA. Langkah 3/4 tetap nilai awal
  hingga tahap penyelesaian AI.
- Jika LCD sibuk, titik waveform boleh diabaikan
  atau diganti titik berikutnya; tidak mengubah
  900 pembacaan ADC untuk model.
- Saat membuka `pTestRun`, instruksi
  `cle 10,255` menghapus keempat kanal.
- Build standalone hanya mengirim perintah
  `tRoast` pada halaman `pResult`: komponen
  probabilitas/origin yang tidak ada pada V7
  tidak ditulis lagi.
- Serial2 tetap 9600 baud. Tidak ada listener
  Raspberry Pi atau penyimpanan CSV.

## Hasil pengujian

- Kontrak SVM30 standalone **PASS** (900 sampel,
  30 fitur, tanpa Pi).
- Kontrak V7 **PASS**: 12 halaman, 22 event V7
  memiliki handler, waveform s0 id10/4ch dan
  hasil pResult.tRoast sesuai firmware.
- Simulasi C++ asli `NextionTransport` dengan
  fake HardwareSerial **PASS**: 4x900 titik
  sintetis, frame terminator FF FF FF,
  skala ADC, `cle`, FIFO penuh ditolak tanpa
  frame parsial, event AI_START/HMI_READY.
- Replay catatan simulator Nextion Editor V7
  dan verifikasi tambahan Cancel **PASS**.
- PlatformIO build **SUCCESS**: 50.500 byte
  Flash dan 4.233 byte RAM global.
- Build ID: `standalone-svm30-v7-20261130`.
- SHA256 HEX revisi:
  `73bc806f416e8902bb4e7f91a5f60b8ef44b295f5668f0e9566aa3e4d07c47d5`.

## Paket rilis privat

`D:\ENOSE\svm30\private\nextion_v7_svm30_release_20261130\`

Berisi HMI V7, TFT V7, HEX hasil kompilasi
dan `manifest.json`. Copy diverifikasi SHA256
dan **tidak diunggah ke GitHub publik**.
TFT ini hanya untuk model NX4827T043_011;
jika unit LCD sebenarnya NX4827P043_011_Y,
harus dibuat build TFT yang sesuai tipe fisik.

## Release gate berikutnya (belum lulus)

Identifikasi LCD fisik, verifikasi keempat
ADS1115, PSU/ground dan rangkaian L293DD/valve,
serta pastikan tidak ada disconnect USB.
Baru lakukan backup dan flash firmware masing-masing
COM3/COM11 secara terawasi, lalu upload TFT
ke Nextion yang sesuai, dan jalankan satu AI Test
lengkap untuk memverifikasi hasil di LCD.
