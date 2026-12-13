# Jejak Tokoh

Portal yang mengelompokkan berita tokoh politik Indonesia dari media kredibel dan independen. Portal diperbarui otomatis tiap 30 menit.

- **Tanpa server dan tanpa biaya.** GitHub Actions mengambil RSS lalu membangun situs statis. Situsnya disajikan lewat GitHub Pages.
- **Tanpa dependensi.** Cukup Python 3.10 ke atas, pakai pustaka standar saja.
- **Transparan.** Kriteria sumber, daftar media, status tiap feed, dan alias yang dicocokkan semuanya tampil di situs.

## Cara kerja

```
RSS media ──► run.py ambil ──► data/artikel.json ──► run.py bangun ──► public/ ──► GitHub Pages
              (cocokkan nama      (arsip 120 hari,      (HTML statis:
               & alias tokoh)      di-commit ke repo)    beranda, per tokoh,
                                                         terbaru, metodologi)
```

## Menyiapkan (sekitar 15 menit)

1. Buat repositori baru di GitHub (publik, supaya Actions dan Pages gratis). Unggah isi folder ini.
2. Buka **Settings → Pages → Build and deployment → Source**, lalu pilih **GitHub Actions**.
3. Buka tab **Actions**, pilih **Perbarui portal**, lalu klik **Run workflow**.
4. Setelah selesai, situs ada di `https://<user>.github.io/<repo>/`.
5. Buka halaman **Metodologi** dan lihat kolom *Status feed*. Kalau ada yang "Bermasalah", perbaiki URL-nya di `config/sumber.json`.

## Yang perlu Anda periksa sebelum dibuka untuk umum

- [ ] `config/sumber.json`: cocokkan URL RSS dengan halaman RSS resmi tiap media. URL Kompas dan Tirto masih kosong. Isi dan verifikasi juga kolom `pemilik`.
- [ ] `config/tokoh.json`: periksa jabatan. Tambahkan alias, dan isi `kecuali` untuk frasa yang sering salah tangkap.
- [ ] `config/situs.json`: nama portal dan tautan untuk laporan koreksi.

## Perintah lokal

```bash
python run.py ambil        # ambil berita
python run.py bangun       # bangun situs ke public/
python -m http.server -d public 8000   # pratinjau di http://localhost:8000
python run.py cek-sumber   # uji semua URL RSS
python run.py sampel 30    # CSV 30 sampel acak (7 hari terakhir) untuk cek akurasi
python -m unittest         # tes
```

## Rutinitas mingguan selama uji 3 bulan

1. Jalankan `python run.py sampel 30`, lalu isi kolom `benar (y/n)`. Catat persentase salah kelompok.
2. Untuk setiap kesalahan, tambahkan frasa ke `kecuali` atau ubah alias tokoh itu.
3. Catat angka pengunjung di dasbor GoatCounter (`https://<kode>.goatcounter.com`). Kodenya diatur di `config/situs.json` → `goatcounter`; kosongkan untuk mematikan analitik.

## Aturan pencocokan

- Pencocokan per kata utuh: `Budi` tidak cocok dengan `Budiman`.
- Peka huruf besar/kecil: `Puan` cocok, `puan` tidak.
- Frasa di `kecuali` dibuang dulu sebelum dicocokkan.
- Hanya judul dan cuplikan RSS yang diperiksa, bukan isi artikel penuh.

## Batasan yang diketahui

- GitHub bisa menunda jadwal cron beberapa menit saat sibuk.
- Sebagian media hanya menyediakan 20–50 item terbaru di RSS-nya, jadi berita yang muncul dan hilang di antara dua pengambilan bisa terlewat.
- Nama yang dipakai lebih dari satu orang tetap perlu `kecuali` atau alias yang lebih spesifik.

## Kapan pindah ke VPS

Kalau uji 3 bulan berhasil dan Anda butuh pencarian penuh di arsip, akun pengguna, notifikasi, atau mengambil isi artikel penuh untuk dianalisis. Kode `portal/` bisa langsung dijalankan dengan cron di VPS.
