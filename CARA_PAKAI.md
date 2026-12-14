# CARA PAKAI — Script Recap Sampling (Short Video + Livestream)

Script ini **ngganti rumus IMPORTRANGE** yang sering #REF.
Semua hitungan dikerjain di laptop (Python), terus hasilnya ditulis ke Google Sheet sebagai **angka biasa (bukan rumus)**, jadi sheet hasilnya ringan dan **nggak mungkin #REF**.

File lama (tracker, Ringkasan/Activation, file LS yang pakai rumus) **nggak disentuh sama sekali**. Script cuma **membaca** file sumber, dan **menulis** ke 2 file output baru.

---

## Isi folder

| File | Fungsinya |
|---|---|
| `sampling_recap.py` | Program utamanya |
| `config.json` | Semua ID file Google Sheet. Kalau ada file/bulan baru, **cukup ubah ini** |
| `requirements.txt` | Daftar library Python |
| `jalankan.bat` | Double-click untuk update manual (Windows) |
| `jalankan_otomatis.bat` | Dipakai Task Scheduler (update otomatis) |
| `credentials.json` | **Kamu taruh sendiri** (kunci akses Google yang udah kamu punya) |
| `.github/workflows/update_sampling.yml` | Jadwal otomatis di GitHub (Langkah 8) |
| `log_sampling.txt` | Muncul otomatis, isi catatan tiap kali jalan / error |

---

## LANGKAH 1 — Install Python (sekali aja)

1. Buka https://www.python.org/downloads/ → download Python **3.11 atau lebih baru**.
2. Jalankan installer. **WAJIB centang "Add python.exe to PATH"** di layar pertama → Install Now.
3. Cek: buka **Command Prompt** (tekan Windows → ketik `cmd` → Enter), ketik:
   ```
   python --version
   ```
   Harus muncul `Python 3.x.x`.

## LANGKAH 2 — Taruh folder & install library (sekali aja)

1. Copy folder `sampling_recap` ke tempat tetap, misalnya `C:\sampling_recap`.
2. Buka Command Prompt, masuk ke folder itu:
   ```
   cd C:\sampling_recap
   pip install -r requirements.txt
   ```
   Tunggu sampai selesai (1–3 menit).

## LANGKAH 3 — Bikin "service account" Google (sekali aja)

Ini semacam "akun robot" yang dipakai script buat baca/tulis Google Sheet.

1. Buka https://console.cloud.google.com/ (login pakai Gmail kantor atau pribadi, dua-duanya bisa).
2. Di atas, klik pilihan project → **New Project** → kasih nama `sampling-recap` → **Create**. Pastikan project itu yang terpilih.
3. Menu ☰ → **APIs & Services → Library**:
   - cari **Google Sheets API** → klik → **Enable**
   - cari **Google Drive API** → klik → **Enable**
4. Menu ☰ → **IAM & Admin → Service Accounts** → **+ Create Service Account**
   - Name: `sampling-bot` → **Create and continue** → langsung **Done** (role nggak perlu diisi).
5. Klik service account yang baru dibuat → tab **Keys** → **Add key → Create new key → JSON → Create**.
   File JSON otomatis ke-download.
6. **Rename** file itu jadi `credentials.json`, lalu **pindahkan ke folder** `C:\sampling_recap`.
   *(Kalau `credentials.json` udah punya, langkah 3 ini lewati aja — cukup pastikan filenya ada di folder.)*
7. **Catat email service account-nya** (bentuknya `sampling-bot@sampling-recap-xxxx.iam.gserviceaccount.com`). Ada di halaman Service Accounts / di dalam file JSON (`client_email`).

> Kalau muncul tulisan "key creation is disabled by policy" (akun kantor diblok), pakai Gmail pribadi untuk langkah 3. Tetap bisa, asal file-filenya di-share ke email service account.
>
> **Jaga file `credentials.json`**: jangan dikirim ke grup / di-upload ke mana-mana.

## LANGKAH 4 — Share file sumber ke service account (sekali aja)

Buka tiap file di bawah → **Share** → paste email service account → pilih **Viewer** → **uncheck "Notify"** → Share.

| File | ID (ada di config.json) |
|---|---|
| RBP X WEI Affiliate Tracker | `1Vn9tCqY...` |
| Tracker Vaseline (dipakai untuk **SKU_MAP**) | `1sM3dRB-...` |
| File TOP MID (list tier creator) | `1CE_3bI5...` |
| ANALYTICS VID OKT | `1LF61kNi...` |
| RAW DATA ANALYTICS VID NOV | `11x4uI0r...` |
| SC Video Analytics DES | `1KqdLyWf...` |
| Respon form SOW (tab VIDEO_IDS) | `1uad80WN...` |
| RAW DATA ANALYTICS LS | `1eZ_mNQt...` |
| Username seeding sample khusus LS | `1c6NvKmX...` |

Kalau kamu bukan owner file-nya dan nggak bisa share, minta tolong owner-nya share ke email service account.

## LANGKAH 5 — File output (sekali aja)

**LS → langsung masuk ke file ACTIVATION** (`2026 ULI Borealis BW Tiktok X WEI Activation`):
- Share file activation ke email service account sebagai **Editor**.
- Script cuma bikin / update tab baru:
  `VASELINE TOP LS CONTENT SAMPLING`, `PONDS TOP LS CONTENT SAMPLING`, `GAL TOP LS CONTENT SAMPLING`, `PONDS NEW LS CONTENT SAMPLING`, `VASELINE / PONDS / GAL / UHBS MEGAMCN LS CONTENT SAMPLING`, dan `RINGKASAN LS`.
- **Tab lain di activation tidak disentuh.** Ada pengaman: kalau ada tab dengan nama sama tapi bukan buatan script, script menolak menimpanya.
- Isinya angka biasa (bukan rumus/importrange), jadi **activation nggak tambah berat**.

**SV → file output terpisah** (karena SV di activation masih pakai rumus yang lama):

1. Bikin Google Sheet **kosong** baru, kasih nama `OUTPUT SAMPLING SV (SCRIPT)`.
2. *(Opsional)* Kalau mau LS juga punya file sendiri, bikin `OUTPUT SAMPLING LS (SCRIPT)`. Kalau nggak, biarkan `ISI_ID_FILE_OUTPUT_LS` di config — LS tetap masuk ke activation.
3. Share file output ke email service account sebagai **Editor**.
4. Ambil ID-nya dari URL. Contoh URL:
   `https://docs.google.com/spreadsheets/d/`**`1AbCdEfGh...xyz`**`/edit`
   Bagian tebal itu ID-nya.
5. Buka `config.json` (klik kanan → Open with → Notepad), ganti:
   ```
   "output_id": "ISI_ID_FILE_OUTPUT_SV",   ← di bagian "sv"
   "output_id": "ISI_ID_FILE_OUTPUT_LS",   ← di bagian "ls"
   ```
   jadi ID file masing-masing (tetap pakai tanda kutip). Save.
   ID file activation udah aku isi di bagian `"output_tambahan"`.

## LANGKAH 6 — Tes dulu (nggak nulis ke Google Sheet)

```
cd C:\sampling_recap
python sampling_recap.py --mode ls --lokal
```
- Script baca semua data, hitung, lalu simpan hasilnya ke folder `hasil\` (file CSV). Buka di Excel untuk dicek.
- LS paling lama di bagian "Baca raw live" (filenya ~830 ribu baris), biasanya 2–5 menit.
- Kalau ada error, lihat bagian **KALAU ERROR** di bawah.

Tes SV juga:
```
python sampling_recap.py --mode sv --lokal
```

## LANGKAH 7 — Jalankan beneran

- Cara gampang: **double-click `jalankan.bat`** → tunggu sampai tulisan "Selesai".
- Atau lewat Command Prompt:
  ```
  python sampling_recap.py            (SV + LS)
  python sampling_recap.py --mode sv  (SV aja)
  python sampling_recap.py --mode ls  (LS aja)
  ```
Hasilnya langsung muncul di 2 file output:
- Tab **RINGKASAN** (paling depan): rekap semua tab per bulan request Okt / Nov / Des.
- 1 tab per kategori (sama seperti tab CONTENT SAMPLING): blok ringkasan di atas, judul kolom di baris 14, data per sample mulai baris 15.
- Di pojok atas tiap tab ada tulisan **"Update: tanggal jam"**, jadi kelihatan kapan terakhir di-update.

## LANGKAH 8 — Update otomatis TANPA laptop nyala (GitHub Actions, gratis)

Script dijalankan di server GitHub tiap 2 jam. Laptop boleh mati.

**A. Bikin repo (sekali)**
1. Daftar / login di https://github.com.
2. Kanan atas **+ → New repository** → nama `sampling-recap` → pilih **Private** (WAJIB private) → **Create repository**.
3. Di halaman repo: **Add file → Upload files** → drag semua isi folder `sampling_recap`
   (`sampling_recap.py`, `config.json`, `requirements.txt`, `CARA_PAKAI.md`, **dan folder `.github`**).
   **JANGAN upload `credentials.json`.** → **Commit changes**.
   > Folder `.github` kadang tersembunyi di Windows. Kalau nggak kelihatan: di File Explorer → View → centang *Hidden items*. Atau bikin manual: Add file → Create new file → nama `.github/workflows/update_sampling.yml` → paste isi file itu.

**B. Simpan kunci sebagai Secret (sekali)**
1. Di repo: **Settings → Secrets and variables → Actions → New repository secret**.
2. Name: `GOOGLE_CREDENTIALS`
3. Secret: buka `credentials.json` pakai Notepad → **Ctrl+A, Ctrl+C** → paste semua isinya ke kotak Secret → **Add secret**.
   (Secret dienkripsi, nggak bisa dilihat siapa pun termasuk kamu, cuma dipakai script.)

**C. Tes jalan**
1. Tab **Actions** → kalau ada tombol "I understand… enable", klik.
2. Pilih **Update Sampling Recap** → **Run workflow** → **Run workflow**.
3. Tunggu ±5–10 menit. Centang hijau = berhasil, cek tab-tab di activation & file output SV.
   Merah = error → klik → klik langkah "Jalankan script" untuk lihat pesannya (atau download "log-sampling" di bagian bawah).

**D. Jadwal**
- Otomatis jalan tiap 2 jam. Mau diubah? Edit baris `cron` di `.github/workflows/update_sampling.yml`:
  - tiap 1 jam: `"0 * * * *"`
  - tiap 3 jam: `"0 */3 * * *"`
  - 3x sehari jam 08, 13, 18 WIB: `"0 1,6,11 * * *"` (jam GitHub = WIB − 7)
- Jadwal GitHub kadang telat 5–20 menit, normal.
- **Penting:** GitHub mematikan jadwal kalau repo nggak ada aktivitas **60 hari**. Kalau kejadian, buka tab Actions → klik **Enable workflow**.
- Kalau `config.json` diubah (misal file bulan baru), ubah juga di GitHub: buka file `config.json` di repo → ikon pensil → edit → Commit.

**Alternatif tanpa GitHub (Windows Task Scheduler):** script jalan dari laptop.
1. Windows → ketik **Task Scheduler** → **Create Basic Task…** → nama `Update Sampling Recap` → Trigger **Daily** jam 08:00 → **Start a program** → pilih `C:\sampling_recap\jalankan_otomatis.bat`, **Start in** `C:\sampling_recap` → Finish.
2. Properties → **Triggers → Edit** → centang **Repeat task every 2 hours** for **1 day**.
3. **Settings** → centang **Run task as soon as possible after a scheduled start is missed** → jadi begitu laptop nyala, langsung update.

---

## PERAWATAN RUTIN

| Kejadian | Yang perlu dilakukan |
|---|---|
| Data video/live harian di-update | **Nggak perlu apa-apa.** Update file analytics / raw LS seperti biasa, script baca ulang tiap jalan. |
| Username LS ditambah | **Nggak perlu apa-apa.** Tambah di file username LS seperti biasa. |
| Sample baru di RBP | **Nggak perlu apa-apa.** |
| Produk sample baru (PC code baru) | Tambah 1 baris di tab **SKU_MAP** tracker Vaseline (brand, PC code, nama, keyword, ukuran). Ini dipakai SV & LS. |
| Bulan baru, misal Januari | Di `config.json`: tambah file analytics Januari di `"analytics"`, lalu sesuaikan bagian `"bulan"`. Kolom per bulan di script saat ini Okt/Nov/Des. Kalau mau ditambah kolom Januari, kabarin dan aku sesuaikan scriptnya. |
| Tab RBP baru (misal "UHBS MID") | Tambah 1 baris di `"tabs"` pada `config.json`, contek baris yang mirip. |
| File analytics ganti (ID baru) | Ganti ID-nya di `config.json`, lalu share file baru ke service account. |

---

## LOGIKA HITUNGAN (biar bisa dijelasin ke atasan)

**Sample**
- Diambil dari tab RBP sesuai config. 1 baris RBP yang isinya beberapa produk dipecah jadi **1 baris per produk (PC code)**.
- Baris yang kolom Notes-nya berisi *batal / cancel / tidak jadi / gak bisa kirim* **tidak dihitung**.
- Tanggal dibaca format Indonesia (`5/10/2026` = 5 Oktober). Tanggal yang ketuker bulan/harinya dibetulin otomatis.
- Tier: TOP/MID dari file TOP MID. Tab MID → MID, tab NEW → MASS, tab MEGAMCN → MEGAMCN. Kalau nggak ada di list: "Not in list".
- **Khusus LS:** hanya creator yang ada di file username LS.

**Pencocokan produk (SV & LS sama)** — pakai SKU_MAP:
- brand harus sama, **dan**
- nama produk TikTok cocok dengan keyword (parent), **dan**
- ukurannya cocok, **atau** nama produk nggak nyebut ukuran sama sekali (bundle/kit).
- Contoh: sample Dewy 200ml → live/video "Dewy Radiance **200ml**" ✔, "Dewy Radiance **330ml**" ✘.

**Short Video**
- Sumber: 3 file analytics (Okt, Nov, Des), plus video dari form SOW yang nggak ada di analytics (GMV 0).
- Dihitung mulai post date 5 Okt 2026.
- Video dihitung kalau **post date ≥ tanggal produk sampai**. Kalau tanggal sampai masih kosong, video nggak dihitung.
- Kolom OKT/NOV/DES = video setelah sampai, dibagi menurut **bulan post date**.
- "SEBULAN (OKT)" = semua video Oktober untuk produk itu (tidak tergantung tanggal sampai), sama seperti tracker lama.
- 5 link video ditampilkan, urut GMV terbesar.

**Livestream**
- Sumber: RAW DATA ANALYTICS LS (Sheet1).
- Live dihitung kalau **tanggal live ≥ tanggal produk sampai** dan produk sample itu ada di live tersebut.
- **LS di tab SV (activation):** tiap tab `... CREATOR / MEGAMCN CONTENT SAMPLING` punya 6 kolom biru di paling kanan: #LS (Okt/Nov/Des), GMV live, LS ID, tanggal live — untuk sample SV yang sama (username + PC, setelah produk sampai). Datanya dari tab bantu `LS_UNTUK_SV` yang diisi script. Jangan hapus tab itu.
- Kolom **SKU LIVE YANG KE-MAPPING** = nama produk di data live yang dihitung sebagai produk sample itu (cocok parent + ukuran). Buat ngecek mapping-nya bener.
- Kolom **TANGGAL LIVE** = daftar tanggal live (setelah produk sampai) untuk produk itu.
- #LS = jumlah sesi live **unik** per produk sample. 1 live yang nampilin 2 produk sample terhitung di 2 baris sample (sama seperti video yang dihitung per sample). GMV = GMV produk itu saja, jadi nggak dobel.
- Kolom OKT/NOV/DES dibagi menurut **bulan tanggal live**.

**Ringkasan per tab** dikelompokkan menurut **bulan request date** (Okt / Nov / Des), sama seperti versi rumus.

---

## KALAU ERROR

Lihat pesan di layar atau buka `log_sampling.txt` (paling bawah = paling baru).

| Pesan | Artinya / solusinya |
|---|---|
| `File kunci tidak ketemu` | `credentials.json` belum ada di folder / salah nama (di GitHub: secret `GOOGLE_CREDENTIALS` belum diisi). |
| `Tab '...' sudah ada dan BUKAN buatan script -> TIDAK ditimpa` | Pengaman bekerja: ada tab lama dengan nama sama. Ganti `akhiran` di config atau rename tab lama. |
| `Tidak punya akses ... Share ke ...@...iam.gserviceaccount.com` | File itu belum di-share ke service account. Share (Viewer untuk sumber, Editor untuk output). |
| `Gagal ... coba lagi N detik` | Google lagi sibuk. Script otomatis coba ulang, biarin aja. |
| `cari tab 'XXX'` + `WorksheetNotFound` | Nama tab di RBP / file LS berubah. Samakan nama tab di `config.json`. |
| `output_id ... belum diisi` | Langkah 5 belum dikerjakan. |
| `'python' is not recognized` | Python belum masuk PATH. Install ulang dan centang "Add python.exe to PATH". |
| `ModuleNotFoundError` | Jalankan lagi `pip install -r requirements.txt`. |
| `Regex SKU_MAP salah di baris N` | Ada keyword/ukuran di SKU_MAP yang penulisannya salah. Baris itu dilewati, sisanya tetap jalan. Betulkan baris N. |

Kalau satu bagian error (misal SV), bagian lain (LS) **tetap jalan**, dan hasil di sheet output yang lama nggak terhapus sampai proses tabnya beres.
