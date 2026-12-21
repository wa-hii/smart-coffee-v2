# RoastSense — How to 101: Operasi dan pemeliharaan mesin E-Nose

**Pembaruan: 22 Desember 2026 (WIB)** | **Untuk:** operator, programmer, dan teknisi laboratorium

Panduan serah terima empat unit Smart Coffee E-Nose. Gunakan nomor seri FTDI sebagai identitas utama, bukan nomor COM. Status di bawah adalah **bukti terakhir yang dapat diperiksa**, bukan sertifikasi bahwa seluruh alat siap digunakan hari ini. Dua Raspberry Pi sedang offline saat pemeriksaan 22 Desember (terakhir terlihat sekitar enam hari sebelumnya); tidak ada port serial yang dibuka, uji aktuator, atau flashing selama penyusunan dokumen. Password, private key, token, dan kredensial kontrol diberikan melalui kanal terpisah; jangan menyimpannya di Git.

## 1. Inventaris empat alat

ID PI-01, PI-02, AVR-01, AVR-02 di bawah merupakan **usulan label operasional**, berdasarkan serial fisik dan peran terakhir dalam catatan, bukan stiker yang sudah ditempel. Tempel label sesuai serial setelah dicocokkan onsite.

| ID | Identitas USB (Windows; port terakhir) | Tipe alat | Firmware/model yang terakhir terbukti tertulis | Kondisi terakhir / tindakan sebelum penggunaan |
| --- | --- | --- | --- | --- |
| PI-01 | A10KMZQJA; COM4 (Linux A10KMZQJ) | ATmega2560 + Raspberry Pi 5 `enose-pi5` | `adaptive-krr10-tor-ming-wavefix-20261209`; Adaptive KRR10 TOR/MING, 10 siklus AI | Flash diverifikasi dan EEPROM sama 9 Des. Sebelumnya G3/G4 RF30 fisik lulus 27 Nov; itu bukan bukti akurasi model baru. Pi offline 22 Des; cek boot, receiver, kalibrasi dan satu sesi lengkap sebelum produksi. |
| PI-02 | A10KMM3SA; COM5 (Linux A10KMM3S) | ATmega2560 + Raspberry Pi 5 `raspberrypi` | `toraja-zone10-pi-20261211`; Toraja Zone10, 10 siklus AI | Flash diverifikasi dan EEPROM sama 11 Des; firmware sebelumnya Tri-Hybrid Ridge10/WebCTL. Pi offline 22 Des; uji receiver kompatibel, HMI/hasil, dan CSV dengan satu sesi. Model khusus TOR, bukan klasifikasi origin umum. |
| AVR-01 | A10KN6X9A; COM3 (Linux A10KN6X9) | Full ATmega2560, tanpa Pi untuk inferensi | `standalone-svm30-v7-20261130`; SVM RBF 30 fitur, 30 siklus AI | Flash, boot dan ADS1115 4/4 terverifikasi 30 Nov; percobaan SVM10 sesudahnya tertahan sebelum upload. Pernah mengalami USB putus saat pergantian valve; belum ada bukti perbaikan listrik atau validasi AI E2E terbaru. Jangan jalankan pengukuran produksi jika gangguan berulang. |
| AVR-02 | A10KNJBLA; COM11 (Linux A10KNJBL) | Full ATmega2560, tanpa Pi untuk inferensi | `standalone-svm30-bench-20261111`; SVM RBF 30 fitur, 30 siklus AI | Flash dan EEPROM diverifikasi 29 Nov. Tri-Hybrid Ridge10 standalone tersedia sebagai kandidat build, **belum ditemukan bukti flash**; uji fisik HMI, ADC, dan AI Test perlu konfirmasi. |

**Perubahan penting:** arsitektur awal PI menggunakan RF500 di Raspberry Pi (30 siklus AI). Firmware terakhir PI-01 dan PI-02 justru melakukan inferensi embedded pada ATmega, sementara Pi berperan sebagai receiver, penyimpan CSV/arsip dan dashboard. Jangan mengganti dengan RF500 atau menyamakan model antarmesin. Standalone berarti tidak membutuhkan Pi untuk menghasilkan prediksi, **bukan** memiliki penyimpanan CSV internal.

| Mode | PI-01 / PI-02 (build Desember) | AVR-01 / AVR-02 (build terbukti November) |
| --- | --- | --- |
| Take Data | 30 siklus, 900 sampel, 15 menit aktif | **Dinonaktifkan** dalam profil SVM30 standalone; gunakan PI-01/02 untuk dataset |
| AI Test | 10 siklus, 300 sampel, 5 menit aktif | 30 siklus, 900 sampel, 15 menit aktif |
| Per siklus | purging 25 s + collecting 5 s, sampling 1 Hz | sama |
| Hasil | label roast di HMI, arsip pada receiver bila didukung | label roast di HMI; origin/probability dapat N/A |

Durasi tidak mencakup pemanasan, persiapan, jeda Pause, dan finalisasi data. Jika firmware fisik berbeda, ikuti build ID aktual setelah diperiksa oleh teknisi; jangan memilih firmware berdasarkan tampilan layar saja.

## 2. Panduan operator: dari menyalakan sampai data tersimpan

### 2.1 Persiapan sebelum menyalakan

1. Catat ID alat, tanggal, operator, ID sampel, roast (Light/Medium/Dark), origin, batch, serta tujuan (Take Data atau AI Test). Gunakan kopi dari satu spesimen/kemasan yang jelas; jangan mencampurkan origin atau roast. Ikuti massa, bentuk biji/gilingan, wadah, dan waktu equilibrasi yang ditetapkan protokol eksperimen; gunakan parameter yang konsisten dan catat nilainya. Jangan mengira massa tertentu sebagai standar bila belum disepakati.
2. Pastikan ruang sensor, wadah dan selang bersih, kering, tidak bocor atau tertekuk. Hindari parfum, pelarut, asap dan aroma sampel sebelumnya. Siapkan udara bersih untuk purging.
3. Periksa kabel sensor, adaptor dan konektor secara visual; gunakan hanya catu yang cocok dengan label alat. Jangan menukar adaptor antaralat berdasarkan bentuk konektornya. Jangan menyentuh PCB terbuka saat menyala.
4. Untuk unit Pi, pastikan catu Pi dan catu PCB sesuai prosedur kelistrikan yang disetujui, serta kabel USB data FTDI terpasang. Jangan menyambungkan 5 V ATmega langsung ke GPIO Pi, atau DB9 tanpa skematik. Lihat [SOP USB bench](STAGE7_USB_ATMEGA_PI_BENCH_SOP.md).
5. Untuk dataset, gunakan unit PI-01/02 yang memakai firmware Take Data. Profil AVR-01/02 hanya untuk AI Test; menghubungkan komputer receiver Windows tidak mengaktifkan Take Data pada firmware standalone.

### 2.2 Menyalakan dan mengenali menu

1. Nyalakan perangkat menggunakan sakelar/catu yang sesuai; pada unit Pi pastikan Pi telah boot dan receiver siap sebelum START. Jangan cabut/pasang kabel data saat sesi berjalan.
2. Tunggu `Splash / Initializing Systems` selesai menuju Home. Pastikan alat idle, tidak menampilkan Alert, dan sensor siap. Lakukan pemanasan hingga respons udara bersih stabil menurut SOP sensor; jangan memulai ketika pembacaan masih drift besar.
3. Pada Take Data, pastikan receiver sudah terhubung ke serial alat yang benar. Pada AI Test standalone, layar dapat menampilkan hasil tanpa Pi/PC.
4. Menu mengikuti 12 halaman Nextion. Keterangan di bawah adalah fungsi; posisi/tombol dan tampilan grafik dapat berbeda menurut TFT yang dipasang.

| Halaman | Fungsi |
| --- | --- |
| pSplash | Inisialisasi sistem |
| pHome | Pilih Take Data, AI Test, Calibrate, Settings, History |
| pTake | Atur roast, origin, dan nomor batch |
| pDataRun | Pantau fase, siklus, progress dan grafik jika tersedia; Pause/Cancel |
| pDataDone | Selesai; kembali Home atau sesi baru |
| pTest | Persiapan AI Test / Start |
| pTestRun | Pantau AI Test, Cancel bila perlu |
| pResult | Hasil roast; origin/confidence bila benar-benar didukung model |
| pCal | Pengambilan baseline/kalibrasi sesuai SOP |
| pSettings | Pengaturan; jangan ubah konfigurasi teknis saat sesi berjalan |
| pHistory | Riwayat yang tersedia di HMI; bukan pengganti file CSV |
| pAlert | Pesan gangguan; telaah penyebab sebelum Retry |

Contoh tampilan V7 dari QA simulator (bukan bukti semua alat memiliki TFT yang sama):

![Tampilan AI Test V7 saat berjalan (simulator)](reports/assets/nextion_v7_running.png)

![Tampilan AI Test V7, QA hasil visual (simulator)](reports/assets/nextion_v7_final.png)

### 2.3 Take Data (pengumpulan dataset)

**Hanya PI-01/02 atau profil akuisisi host yang telah diverifikasi.** Source kedua firmware SVM30 standalone menampilkan `MODE DATA TIDAK TERSEDIA`; tidak ada stream Take Data untuk disimpan sekalipun disambungkan ke komputer. Jangan mencoba memaksa mode ini lewat serial.

1. Pastikan receiver siap (bagian 3 untuk Pi atau 4 untuk Windows).
2. Pasang sampel sesuai protokol, rapatkan wadah dan selang pada posisi yang benar.
3. Dari Home pilih **Take Data**. Pilih tingkat roasting, origin, dan batch yang sesuai buku catatan. Contoh **L-TOR B70** = Light, Toraja, batch 70. Gunakan batch unik sesuai aturan dataset, jangan menimpa pengukuran terdahulu.
4. Cocokkan kembali label sebelum menekan **Start**. Alat mengulang 25 detik purging (udara bersih) lalu 5 detik collecting (udara dari sampel).
5. Biarkan 30 siklus selesai. Pantau fase, progress, grafik/sensor, dan receiver. Jangan membuka wadah atau mengganti sampel. Pause bila diperlukan dan hanya jika versi HMI mendukungnya; catat jeda.
6. Setelah `Data Done`, tunggu receiver menyelesaikan validasi dan penutupan file. LCD selesai **tidak otomatis membuktikan** CSV telah tersimpan lengkap.
7. Periksa file: nama/label/batch benar, 900 baris data (di luar header), 30 siklus, 750 baris purging + 150 collecting, 10 kanal ADC, indeks tidak duplikat, kolom sensor tidak kosong, waktu aktif mendekati 900 s. Catat lokasi file dan status QA. Jangan mengisi baris hilang secara sintetis.
8. Jika Cancel, disconnect, timeout, atau timing fault: hentikan dengan aman, simpan sebagai sesi parsial/incomplete, catat sebab, lalu ulangi dengan nama sesi/batch unik setelah masalah ditangani. Jangan memasukkan sesi parsial ke dataset training.

### 2.4 AI Test (prediksi roasting)

1. Siapkan sampel seperti Take Data. Pastikan model sesuai domain; PI-02 untuk **Toraja** dan PI-01 untuk domain **TOR/MING** sesuai firmware bukti terakhir, bukan semua origin.
2. Pilih **AI Test** → **Start AI Test**. Perhatikan jumlah siklus di unit: 10 (5 menit) untuk dua Pi build Desember; 30 (15 menit) untuk dua firmware SVM30 standalone terverifikasi November.
3. Tunggu `pResult`. Catat hasil Light/Medium/Dark, ID alat, build ID/model, label acuan bila diketahui, dan kondisi sesi. Hasil `N/A` atau confidence kosong bukan prediksi yang valid; jangan mengubahnya menjadi angka atau origin buatan.
4. Untuk unit Pi, cek arsip AI Test terpisah dari Take Data (bagian 3.3). Untuk standalone tanpa komputer, tulis hasil secara manual; tidak ada jaminan file CSV otomatis. Jangan memasukkan output prediksi sebagai label ground truth.
5. Jika menilai akurasi, gunakan sampel acuan independen, uji berulang per kelas dan alat; satu hasil benar bukan ukuran akurasi.

### 2.5 Setelah selesai

Kembali ke Home/IDLE, lepaskan sampel setelah aktuator aman, bersihkan wadah sesuai SOP, dan pastikan alat siap untuk sampel berikutnya. Untuk mematikan Pi, setelah semua sesi selesai dan file tersimpan, gunakan shutdown OS melalui SSH (`sudo shutdown -h now`) **hanya dengan izin operator**, tunggu Pi berhenti, lalu ikuti urutan pemutusan daya yang disetujui. Jangan memutus daya saat menulis file atau melakukan flash.

## 3. Raspberry Pi 5: akses, menjalankan program, dan arsip

### 3.1 Identitas host

| ID alat | Hostname | SSH user | IP Tailscale | FTDI Linux / symlink stabil |
| --- | --- | --- | --- | --- |
| PI-01 | enose-pi5 | enose-v3 | 100.103.211.125 | A10KMZQJ; /dev/serial/by-id/usb-FTDI_FT232R_USB_UART_A10KMZQJ-if00-port0 |
| PI-02 | raspberrypi | raspi5 | 100.94.161.96 | A10KMM3S; /dev/serial/by-id/usb-FTDI_FT232R_USB_UART_A10KMM3S-if00-port0 |

Kedua Pi berkomunikasi ke ATmega melalui USB FT232R pada 115200 baud. Sambungan Pi–ATmega bukan UART GPIO. Gunakan perangkat yang berada pada tailnet dan akun berizin; alamat Tailscale bukan alamat publik. Jangan membuka port dashboard/SSH ke internet, membagikan password di repositori, menonaktifkan host-key checking, atau menggunakan private key bersama.

Dari Windows PowerShell (atau terminal Linux):

```powershell
tailscale status
ssh enose-v3@100.103.211.125
# atau, untuk PI-02:
ssh raspi5@100.94.161.96
```

Jika host tidak online, periksa catu Pi, jaringan Wi-Fi/Ethernet, koneksi Tailscale, dan izin akses. Cocokkan fingerprint host key melalui administrator saat pertama terhubung. Password atau akses SSH key diberikan secara terpisah.

### 3.2 Memeriksa dan menjalankan receiver

Receiver historis menggunakan cron `@reboot` dengan supervisor dan satu pemilik port serial. Nama listener tetap `rf500_pi_persistent_listener.py` meskipun versi baru dapat merekam frame AI embedded. Jangan menganggap nama file berarti model aktif adalah RF500.

Setelah SSH, gunakan blok yang **sesuai unit**:

```bash
# PI-01
ROOT="$HOME/smart-coffee-stage7/rf30_staging/com4_integration_20261117/always_on"
# PI-02: gunakan ini sebagai gantinya
# ROOT="$HOME/smart-coffee-stage7/rf30_staging/com5_integration/always_on"
cd "$ROOT" || exit 1
ls -l /dev/serial/by-id/
pgrep -af rf500_pi_persistent_listener.py
pgrep -af rf500_pi_boot_supervisor.sh
tail -n 40 supervisor.log
crontab -l
```

1. Pastikan symlink menunjuk serial yang benar; `/dev/ttyUSB0` tidak selalu tetap. Periksa log heartbeat terbaru, READY dan tidak ada mismatch build/protokol atau sesi aktif yang terbengkalai. Jika stale/offline, status tidak dapat dianggap READY.
2. Jika listener hidup dan cocok, **biarkan**; tidak perlu menjalankan ulang saat setiap pengukuran.
3. Jika tidak jalan, periksa log, ruang disk (`df -h "$HOME"`), proses pemilik port (`fuser /dev/ttyUSB0`, sesuaikan target), dan crontab yang telah dipasang. Jangan membuka serial monitor bersamaan.
4. Setelah operator memastikan IDLE, receiver lama berhenti, tidak ada lock/proses lain dan jadwal cron masih mengacu supervisor yang sesuai, administrator dapat menjalankan **perintah supervisor identik dengan cron** satu kali (bukan listener kedua):

```bash
cd "$ROOT" || exit 1
test -f rf500_pi_boot_supervisor.sh || exit 1
nohup /usr/bin/flock -n "$ROOT/cron.lock" /bin/bash "$ROOT/rf500_pi_boot_supervisor.sh" >> "$ROOT/supervisor.log" 2>&1 &
tail -n 30 "$ROOT/supervisor.log"
```

Perintah recovery di atas mengacu konfigurasi tercatat November; cek cron dan file aktual sebelum dipakai. Jika berbeda, jangan menginstal ulang atau menimpa runtime secara otomatis. Receiver terbaru (Adaptive/Zone10) dapat membutuhkan modul kompatibel dengan event/metadata 300 sampel; Pi offline saat pemeriksaan ini sehingga versi aktif Desember tidak dapat dibuktikan. Jika perlu mengaktifkan atau memperbarui runtime, lakukan melalui teknisi, dengan backup, pemeriksaan hash, dan uji satu sesi terawasi.

### 3.3 Lokasi file hasil

| Jenis | Lokasi pada Pi (setelah SSH) |
| --- | --- |
| Take Data | `~/smart-coffee-stage7/data/raw/` |
| Take Data tidak lengkap | folder `incomplete/` atau berkas bertanda `INCOMPLETE` di dalam area data; periksa implementasi receiver |
| AI Test embedded (PI-01) | `~/smart-coffee-stage7/rf30_staging/com4_integration_20261117/always_on/svm10_recordings/` |
| AI Test embedded (PI-02) | `~/smart-coffee-stage7/rf30_staging/com5_integration/always_on/svm10_recordings/` |
| Arsip RF500 lama | folder `recordings/` di direktori always_on masing-masing unit |
| Log | `supervisor.log` di direktori always_on masing-masing unit |

Contoh pemeriksaan, tidak membuka serial atau menjalankan aktuator:

```bash
ls -lt "$HOME/smart-coffee-stage7/data/raw/" | head -20
ls -lt "$ROOT/svm10_recordings/" | head -20
find "$ROOT/svm10_recordings" -name manifest.json -printf '%TY-%Tm-%Td %TT %p\n' | sort -r | head
# untuk satu CSV lengkap: hitung record (header tidak dihitung)
python3 -c 'import csv,sys; print(sum(1 for _ in csv.DictReader(open(sys.argv[1],newline=""))))' "$HOME/smart-coffee-stage7/data/raw/L-TOR_B70.csv"
```

Ganti nama file dengan hasil aktual. Gunakan manifest/CSV untuk memeriksa kelengkapan dan metadata; jangan menganggap semua arsip AI merupakan data berlabel. Salin berkas lengkap ke laptop (contoh dijalankan dari laptop):

```powershell
scp enose-v3@100.103.211.125:smart-coffee-stage7/data/raw/L-TOR_B70.csv .
# PI-02: ganti host dengan raspi5@100.94.161.96
```

Dashboard opsional V7: `http://100.103.211.125:8765` dan `http://100.94.161.96:8765` (hanya tailnet tepercaya; service belum terverifikasi aktif sekarang). Untuk memeriksa service: `systemctl --user status roastsense-web-v7.service` atau `systemctl --user status roastsense-web-v7-pi2.service` sesuai Pi. Web lama merupakan monitor read-only; ada kandidat web-control Pi-02, tetapi jangan mengoperasikan actuators dari web kecuali kontrol dan otorisasinya sudah diuji. LCD merupakan jalur operasi utama.

## 4. Receiver Windows (untuk penyimpanan data USB)

Gunakan [panduan receiver Windows](../windows_receiver/README_WINDOWS_RECEIVER.md). Untuk tiga perangkat pada satu laptop, gunakan [panduan multi-device](../windows_receiver/README_THREE_DEVICES.md), bukan tiga proses dengan folder dan mutex sama.

1. Siapkan Python 64-bit yang kompatibel, driver FTDI, dan paket receiver yang cocok dengan firmware. Ekstrak ke folder yang dapat ditulis (misal Documents/SmartCoffee_Receiver).
2. Untuk pemasangan awal, jalankan `windows_receiver\INSTALL_ON_THIS_LAPTOP.bat`. Jika receiver dikonfigurasi manual, cek port/serial, dependency, dan protokol sebelum membuka COM.
3. Contoh perintah **ketika IDLE**, untuk PI-01 yang sementara digunakan dengan komputer Windows, bukan dengan Pi pada saat yang sama:

```powershell
python scripts/check_usb_receiver.py --expect-port COM4 --usb-serial A10KMZQJA
python scripts/receiver_preflight.py
python scripts/lcd_acquisition_service.py --port auto --usb-serial A10KMZQJA --baud 115200
```

Ganti identitas untuk alat lain. Baris ke-3 membuka serial; jalankan hanya bila receiver lain tidak memegang port dan firmware mengirim stream Take Data yang kompatibel. Firmware SVM30 standalone menonaktifkan Take Data; receiver Windows tidak mengubah keterbatasan tersebut. Untuk PI build baru, validasi satu sesi Take Data sebelum menggunakan receiver Windows sebagai pengganti Pi.

4. Pastikan `logs/acquisition_service.status.json` menunjukkan connected pada serial yang tepat; periksa `receiver_root` dan `data_raw_dir`. Baru mulai Take Data di HMI. CSV berada di `data/raw/` relatif terhadap direktori instalasi receiver, **bukan selalu checkout repo**; baseline pada `data/baseline/`; sesi gagal pada `data/raw/incomplete/`.
5. Simpan salinan CSV lengkap; jangan memindahkan file staging saat proses berjalan. Tanpa receiver yang kompatibel dan aktif, tidak ada jaminan pemulihan data lama dari MCU.

## 5. Programmer: build, upload firmware dan penelusuran versi

### 5.1 Pemetaan Git, kandidat, dan artefak flash

Repo: `wa-hii/smart-coffee-v2`. Branch dokumentasi/pengembangan: `wahyu`. Acuan RF30 lama: `firmware/pi5-rf500`, paket `fix/` dari rilis `7ca54163`, source profil waveform `de053ec6`. **Bukan HEX pengganti otomatis untuk unit saat ini.**

| ID | Branch/commit rujukan yang teridentifikasi | Lokasi proyek/artefak acuan (Windows) |
| --- | --- | --- |
| PI-01 | Branch riset terkait `research/svm10-retrain-relabel-20261201`; firmware adaptive WaveFix terbaru berupa proyek lokal, branch/commit penyusun exact image belum terbukti | `D:/ENOSE/adaptive-krr10-wavefix`; env `adaptive_krr10_wavefix`; manifest `deployment/backup_20261209_160943/manifest.json` |
| PI-02 | `svm-kkr-10@a5a76c29` adalah Tri-Hybrid terdahulu, **bukan Zone10**. Commit exact Zone10 belum tercatat; source/HEX lokal terverifikasi | `D:/ENOSE/toraja-zone10-pi`; env `toraja_zone10_pi`; manifest `deployment_com5/backup_20261211_161005/manifest.json` |
| AVR-01 | `firmware/atmega2560-svm30@f7735170` (integrasi V7); `78e56c64` (bukti flash); `2decd819` di branch SVM10 mencatat upload kandidat tertahan | `D:/ENOSE/svm30`; env `svm30_standalone`; paket privat `private/nextion_v7_svm30_release_20261130`; manifest `private/com3_svm30_v7_deployment/backup_20261130_144641/manifest.json` |
| AVR-02 | `firmware/atmega2560-svm30@4163304d` (profil terpisah); `8eb5f892` (bukti flash), asal historis `7db96db0` | `D:/ENOSE/svm30`; env `svm30_standalone`; manifest `private/com11_svm30_deployment/backup_20261129_203953/manifest.json` |

Fingerprint SHA-256 HEX aplikasi terakhir yang diverifikasi melalui bootloader (bukan hash keseluruhan Flash):

| ID | SHA-256 |
| --- | --- |
| PI-01 | `33c9a4cc674a0bf8407a695cfdfabf4942acf0026bf7fbe010a1ace1da382717` |
| PI-02 | `cd3228bf99376a7aa0f49fb7a7f3145959d4da1cf41225d7a9b8f69b229e866e` |
| AVR-01 | `73bc806f416e8902bb4e7f91a5f60b8ef44b295f5668f0e9566aa3e4d07c47d5` |
| AVR-02 | `6d6b45f0bfcfda0c14b9cd6de1e9a32479e92ab3ee1cccd8e69dce3d530eeba2` |

Kandidat terpisah: `svm-kkr-10@a5a76c29` (Tri-Hybrid Ridge10 TOR/MING, model pada `firmware/tri-hybrid-ridge10/src/kernel_ridge_model.h`; 10 siklus AI), `atmega-standalone@41bd5d37` (profil Tri-Hybrid standalone; AI Test 5 menit, Take Data dinonaktifkan). Keduanya **bukan bukti ter-flash pada AVR-01/02**. Ada pula proyek lokal tri-hybrid-standalone-v2 dan toraja-zone10-standalone tanpa bukti flash yang ditemukan. Jangan mempromosikan kandidat hanya karena build lulus atau `upload_port` tertulis di ini.

### 5.2 Prosedur upload yang wajib

**Hanya programmer berwenang, dengan alat IDLE, operator hadir, dan persetujuan flash khusus untuk unit yang benar.** Jangan menggunakan firmware silang, jangan menghapus EEPROM, dan jangan mem-flash alat yang belum diketahui kondisi suplai/valve. Simpan backup di penyimpanan privat, bukan Git.

1. Cocokkan serial USB dengan stiker ID, pilih COM aktual (`pio device list` / Device Manager). Cek MCU signature ATmega2560 `0x1e9801`. Hentikan hanya receiver yang memegang target ketika idle; jangan mengganggu unit lain.
2. Pastikan sumber dan model benar (tabel 5.1), gunakan worktree/direktori tersendiri agar perubahan lokal dan branch lain aman. Periksa `git status --short --branch`, `git rev-parse HEAD`, dan model/header yang diperlukan. Contoh membuka source historis tanpa berpindah branch pada checkout aktif:

```powershell
git fetch origin
git worktree add --detach D:\ENOSE\avr_release_review 78e56c64
cd D:\ENOSE\avr_release_review
```

3. Build offline; pilih **satu** sesuai target. Untuk firmware PI lokal, jalankan dari proyek masing-masing, bukan root repo `wahyu`. Header model privat AVR harus tersedia dan lolos verifikasi manifest.

```powershell
# PI-01 (adaptive WaveFix / 10 siklus)
cd D:\ENOSE\adaptive-krr10-wavefix
pio run -e adaptive_krr10_wavefix
# PI-02 (Toraja Zone10 / 10 siklus)
cd D:\ENOSE\toraja-zone10-pi
pio run -e toraja_zone10_pi
# AVR-01/02, source/release yang sesuai
cd D:\ENOSE\svm30
python scripts/verify_embedded_standalone_package.py
pio run -c scripts/platformio_svm30_standalone.ini -e svm30_standalone
```

Build AVR dari checkout riset yang berbeda boleh menghasilkan HEX berbeda; **jangan upload** hasilnya kecuali hash cocok release yang dipilih. Untuk AVR-01, gunakan paket V7 privat yang dirujuk manifest; untuk AVR-02, gunakan paket SVM30 terverifikasi. Untuk PI source lokal yang belum terikat commit, simpan snapshot/hashes dulu, jangan mengklaim reproducible commit.

4. Gunakan prosedur guarded deployment: baca dan verifikasi backup Flash 262.144 byte serta EEPROM 4.096 byte dua kali, tetapkan checksum, periksa signature/range HEX, pastikan target COM dan FTDI cocok. Script rujukan: `deploy_guarded_wavefix.py` pada PI-01; `deploy_guarded_com5.py` pada PI-02; `scripts/com3_svm30_v7_guarded_deploy.py` pada AVR-01; `scripts/com11_svm30_guarded_deploy.py` pada AVR-02. Script target-spesifik tidak boleh dijalankan untuk serial lain; baca source dan opsi sebelum memakai. Catatan approval historis bukan persetujuan flash baru.
5. Pada prosedur yang memakai PlatformIO standar, sintaks upload adalah `pio run -e NAMA_ENV -t upload --upload-port COM_AKTUAL` (untuk AVR tambahkan `-c scripts/platformio_svm30_standalone.ini`). **Jangan menjalankan upload standar jika belum memenuhi backup, verifikasi hash, signature, dan persetujuan; utamakan guarded script** yang telah memverifikasi target. Jangan melakukan erase/fuse/EEPROM write atau auto-calibrate. Jika timeout bootloader, berhenti; tidak memaksa programmer/protokol alternatif atau ISP tanpa SOP.
6. Setelah upload, verifikasi independen Flash dan baca ulang EEPROM (hash harus identik), cek boot `FW_HELLO` (build ID, siklus, 10 kanal), ADS1115 4/4, HMI Serial2 9600 dan idle. Perhatikan reset DTR yang mungkin terjadi saat serial dibuka. Jangan membuka serial dengan listener host aktif.
7. Dengan operator hadir, pada unit Pi jalankan satu sesi Take Data terawasi → cek CSV (900 row) → satu AI Test sesuai durasi profil → verifikasi hasil dan arsip. Pada standalone, Take Data dinonaktifkan; uji AI Test dan catat hasil secara manual. Jika gagal, pisahkan data dan gunakan backup unit itu saja untuk rollback oleh teknisi; jangan menyalin EEPROM dari unit lain. Catat tanggal, unit, branch/commit atau label snapshot lokal, SHA-256 HEX, status flash/EEPROM, TFT, QA fisik, dan operator.

### 5.3 Nextion TFT terpisah

Flash ATmega **tidak** mengganti TFT. Model Basic `NX4827T043_011` memiliki paket V7 di `fix/nextion/RoastSense_NX4827T043_011_WAVEFORM_RF30_V7.HMI` dan `.tft` dengan manifest rilis. Untuk varian Intelligent (mis. NX4827P043), gunakan artefak khusus model fisik yang sudah diverifikasi; jangan mengunggah Basic ke Intelligent. Cek model di label LCD, buka HMI di Nextion Editor, compile 0 error, validasi 12 halaman/event, kemudian upload TFT secara terpisah sesuai SOP. Uji navigasi dan Cancel dengan operator. Rujuk [QA V7](reports/2026-11-27_NEXTION_V7_TESTRUN_QA.md).

## 6. Troubleshooting praktis

| Gejala / pesan | Pemeriksaan dan tindakan |
| --- | --- |
| Layar berhenti di Initializing Systems / Home tidak muncul | Pastikan catu sesuai, layar dan MCU boot. Periksa kabel Serial2 silang TX–RX dan GND ketika semua daya mati; cocokkan model TFT serta build firmware. Jangan flash asal. |
| ADS1115 0/4 atau SHT30 hilang | Hentikan pengukuran; cek log I2C (alamat 0x44, 0x48–0x4B), kabel SDA/SCL, catu sensor, konektor, teknisi memeriksa rangkaian. Jangan menggunakan dataset bila kanal tidak lengkap. |
| Sensor belum dikalibrasi / R0 tidak ada | Jangan menyalin EEPROM, mengaktifkan flag kalibrasi saat kopi terpasang, atau menganggap nilai ppm valid. Ikuti clean-air SOP; baseline 60 sampel (jika profil mendukung) berbeda dari penulisan R0. Dokumentasikan kalibrasi per unit. |
| COM tidak muncul, berubah, akses ditolak | Cek driver FTDI, kabel data, Device Manager dan serial USB; `windows_receiver\TEST_PORT_DETECTION.bat`. Satu port satu receiver; tutup program lain saat idle. |
| Windows receiver tidak jalan / Python atau pip error | Jalankan `windows_receiver\DIAGNOSE_WINDOWS_10.bat`, periksa interpreter 64-bit, dependency pyserial/numpy/pandas, izin folder, internet/proxy. Baca log/status receiver; jalankan `START_RECEIVER_DEBUG.bat` saat idle. |
| Pi offline / SSH gagal | Catu, jaringan, Tailscale status, ACL/host key, dan SSH user. Jangan reinstall atau reset password tanpa persetujuan. |
| Pi online tapi listener WAIT/ERROR atau CSV kosong | Cek symlink FTDI (jangan tertukar Pi), pgrep, supervisor.log, disk dan kecocokan build/protokol. Restart hanya setelah IDLE. Pada model embedded, receiver lama RF500 dapat tidak menerima event 10 siklus; gunakan receiver yang kompatibel. |
| CSV kosong/patah, kurang dari 900 record, baris sensor kosong | Tunggu finalize, audit event ACQ_COMPLETE, indeks, ADC, phase dan deadline. Cek file incomplete, logs dan folder instalasi sebenarnya. Jangan menambal data hilang; ulangi sesi setelah penyebab diatasi. |
| USB putus ~25 s setelah Start, berulang tiap 30 s | Kasus COM3: dugaan gangguan listrik saat valve berganti fase, belum terbukti penyebabnya. Cancel; jangan ulangi produksi. Periksa log kernel `journalctl -k` dan ikuti [laporan isolasi hardware](reports/2026-11-25_COM3_FT232R_30S_USB_DISCONNECT_HARDWARE_ISOLATION.md). Teknisi memeriksa rail, ground, driver, kabel, proteksi dengan prosedur aman; jangan lepas coil live atau gabungkan VBUS dan rail eksternal. |
| AVRDUDE timeout / signature salah | Hentikan. Cocokkan serial, listener idle, model MCU, bootloader, kabel dan daya. COM terdeteksi bukan bukti MCU merespons. Jangan retry tanpa batas atau membakar bootloader/EEPROM secara sembarang. |
| AI Test N/A / selalu Light atau Dark | Cek durasi dan jumlah sampel, build ID, model khusus origin (TOR/MING vs TOR), kestabilan baseline, kondisi sensor dan waktu acquisition. Pada model host historis cek ACK; pada embedded periksa event hasil. Lakukan pengujian acuan; jangan mengubah label ground truth atau klaim akurasi. |
| Grafik HMI tidak muncul atau waveform salah | Cek kompatibilitas TFT dan firmware (ID waveform sesuai kontrak). Grafik adalah indikator, bukan data raw; verifikasi CSV sendiri. Jangan mengganti TFT saat sesi aktif. |
| Valve/pompa abnormal, panas, bau hangus, kebocoran | Cancel jika aman, hentikan penggunaan dan putus daya sesuai SOP keselamatan; minta teknisi onsite. Jangan menguji aktuator manual dari serial sebagai troubleshooting rutin. |

## 7. Bagian dalam dan wiring

**Skema konseptual berbasis firmware; bukan skematik PCB atau panduan menyambung ulang daya.** Nomor pin hanya referensi logis; konfirmasi jalur PCB custom dan model komponennya.

```mermaid
flowchart LR
    S[10 sensor gas] --> ADC[4 ADS1115]
    ADC -->|I2C| MCU[ATmega2560]
    ENV[SHT30] -->|I2C| MCU
    MCU <-->|Serial2 9600| HMI[Nextion]
    MCU --> DRV[L293DD driver valve]
    DRV --> V[Solenoid valve]
    MCU <-->|FT232R USB 115200| HOST[Pi 5 atau PC receiver]
    HOST --> CSV[(CSV / arsip)]
```

| Koneksi logis | Pemetaan yang tercatat |
| --- | --- |
| I2C MCU | SDA D20, SCL D21; nomor header Arduino Mega, bukan pin kemasan MCU |
| Sensor lingkungan | SHT30, alamat 0x44 |
| ADS1115 0x48 | A1 TGS822; A2 MQ135; A3 MQ3 |
| ADS1115 0x49 | A0 TGS2611; A1 TGS2620 |
| ADS1115 0x4A | A0 TGS2600; A1 TGS2602 |
| ADS1115 0x4B | A3 MQ8; A1 TGS813; A2 TGS816 |
| Nextion TX → MCU RX2 | PH0/RXD2, TQFP pin 12, Mega header D17 |
| Nextion RX ← MCU TX2 | PH1/TXD2, TQFP pin 13, Mega header D16 |
| USB host | FT232R via USB; Serial 115200; host Pi menggunakan USB, bukan GPIO langsung |
| Driver valve | L293DD IN3 D10 dan IN4 D11 (referensi source); OUT3/OUT4 ke valve; purging/stop solenoid OFF. Rating fisik dan wiring harus dicocokkan label/skema. |

Pompa, port pneumatic valve, rail daya, fuse, regulator, proteksi backfeed, routing FT232R, serta nomor pin konektor fisik **belum dikonfirmasi dari foto bagian dalam/skema aktual**. Jangan menetapkan tegangan/arus berdasarkan tebakan, atau menyambung kabel sesuai diagram konseptual.

### 7.1 Foto aktual unit terbuka — menunggu dokumentasi operator

Foto panel luar yang pernah diinspeksi tercatat di [laporan foto USB PCB custom](reports/2026-10-13_AUDIT_FOTO_USB_PCB_CUSTOM_G0.md), tetapi routing dan bagian dalam tidak terlihat. Belum ditemukan file foto aktual bagian dalam yang dapat diidentifikasi dari repository. Tidak dibuat gambar rekonstruksi yang disamarkan sebagai foto. Dengan **catu dimatikan** dan tanpa membongkar bagian berbahaya, operator dapat mengirim foto unit yang masih terbuka lalu simpan di `docs/assets/operate-101/` (nama di bawah adalah rencana, bukan tautan file yang sudah ada).

| Nama file rencana | Yang harus terlihat | Status |
| --- | --- | --- |
| `01-unit-overview.jpg` | ID/label unit, keseluruhan bagian dalam, posisi PCB dan wadah | PENDING |
| `02-pcb-top.jpg` | PCB atas: ATmega2560, FT232R, ADS1115/driver dan konektor | PENDING |
| `03-pcb-bottom.jpg` | PCB bawah/jalur konektor (jika terlihat tanpa pembongkaran berisiko) | PENDING |
| `04-sensor-wiring.jpg` | konektor sensor, SDA/SCL, label sensor, arah konektor | PENDING |
| `05-hmi-usb-wiring.jpg` | TX/RX/GND Nextion, USB FT232R, Pi bila ada | PENDING |
| `06-pump-valve-tubing.jpg` | pompa, valve, port dan jalur selang purging/collecting | PENDING |
| `07-power-labels.jpg` | label adaptor, input/daya dan rating valve; tanpa kredensial/QR sensitif | PENDING |

Sertakan tanggal, ID/serial unit, keterangan setiap foto, warna kabel/label konektor yang benar-benar teramati, dan konfirmasi teknisi. Bedakan koneksi yang terlihat dari dugaan. Jangan mencantumkan password, QR akses, token, atau private key pada foto.

## 8. Checklist serah terima per alat

- [ ] Cocokkan stiker ID dengan nomor seri FTDI, tipe LCD, label catu dan lokasi alat.
- [ ] Periksa wiring/selang dan keamanan daya; lampirkan foto bagian dalam.
- [ ] Verifikasi boot build ID, firmware/HEX, ADS1115 4/4, SHT30, baseline/kalibrasi.
- [ ] Khusus Pi: SSH/Tailscale, symlink USB, satu receiver READY, ruang disk, file hasil.
- [ ] Khusus Pi/profil akuisisi host: uji Take Data satu sesi lengkap 900 row/30 siklus, cek data dan waktu. Untuk standalone, tandai N/A sesuai profil.
- [ ] Uji AI Test sesuai profil/roast acuan; simpan prediksi dan catat batas akurasi.
- [ ] Uji Cancel/Alert sesuai SOP, pastikan kondisi aman dan file parsial terpisah.
- [ ] Tulis tanggal/hasil, pemilik alat, kendala dan tindakan berikutnya; simpan kredensial di kanal terpisah.

## 9. Sumber verifikasi dan pembaruan

- Catatan branch `firmware/atmega2560-svm30`: `docs/FOUR_DEVICE_FIRMWARE_MATRIX.md`; `git show 8eb5f892:docs/reports/2026-11-29_COM11_SVM30_STANDALONE_FLASH_VERIFIED.md`; `git show 78e56c64:docs/reports/2026-11-30_COM3_SVM30_V7_FLASH_AND_BOOT_VERIFIED.md`; `git show 2decd819:docs/reports/2026-11-30_COM3_SVM10_PREFLIGHT_BACKUP_FLASH_BLOCKED.md`.
- Catatan Pi: [PI-01 rebind](reports/2026-11-27_PI5_A10KMZQJ_REBIND.md), [PI-02 receiver](reports/2026-11-23_PI5_2_RF500_COM5_READY.md), [PI-01 G3/G4](reports/2026-11-27_WAVEFORM_RF30_V5_G3_G4_HARDWARE_QA.md), [autostart](reports/2026-11-17_PI5_RF500_PERSISTENT_AUTOBOOT_LISTENER.md).
- Manifest deployment lokal Desember: lihat tabel 5.1. Log flash dan EEPROM readback mendukung bukti write/verify, tetapi hardware belum diuji ulang 22 Desember. Source terbaru PI-01/02 perlu diarsipkan sebagai commit khusus bila ingin checkout reproducible.
- Pemetaan pin: `src/sensor.cpp`, `src/actuator.h`, `src/actuator.cpp`, [kontrak sistem](02_KONTRAK_SISTEM_DAN_KEPUTUSAN_TAHAP0.md), [SOP bench](SOP_BENCH_TAHAP1.md).
- Setelah perubahan firmware/model/receiver, **perbarui baris unit yang berubah saja** dengan serial, commit/hash, build, waktu pengujian, hasil dan sumber bukti. Jangan mengisi data perangkat atau foto yang belum terverifikasi.
