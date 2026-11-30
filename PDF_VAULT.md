# Catatan teknis Stream XOR pada brankas PDF

## Database dan format data

- `pdf_vault_config` menyimpan salt dan verifier brankas PDF. `pdf_documents` menyimpan metadata dan isi terenkripsi, ukuran, serta waktu pembaruan. Sertakan kedua tabel saat membuat backup.
- Setiap blob berisi tag HMAC-SHA256 32 byte, nonce 16 byte, lalu ciphertext XOR. Kunci 32 byte diturunkan dengan scrypt. HMAC menggunakan awalan berbeda untuk keystream dan tag. Format ini dibuat untuk simulasi perkuliahan.
- Tabel `vault` dan `notes` memuat catatan teks dari versi lama. Brankas PDF memakai tabel dan kunci sendiri.
- File berbagi `.xpdf` menambah header `XPDF`, versi, dan salt sendiri. Nama, deskripsi, dan isi PDF dilindungi dengan password berbagi. Hasil ekspor merupakan PDF biasa.
- Ukuran maksimum PDF 10 MiB. Pemeriksaan file memakai awalan `%PDF-`. Bila MySQL menolak PDF besar, periksa `max_allowed_packet` server. Nilai 32 MiB memberi ruang untuk pengiriman data biner.

## Pengujian

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Untuk mengaktifkan tes integrasi, impor `database.sql` ke MySQL uji dan atur `PDF_MYSQL_TEST=1`. Tes memakai tabel sementara pada koneksi root lokal. Port bisa diatur dengan `PDF_MYSQL_PORT` dan bernilai 3306 secara default.

## Build installer Windows

Jalankan dari folder proyek setelah memasang dependensi aplikasi dan Inno Setup 6.

```powershell
.\.venv\Scripts\python.exe -m pip install pyinstaller
.\.venv\Scripts\python.exe -m PyInstaller --noconfirm --distpath dist/v1.2.3 --workpath build/v1.2.3 CatatanPrivat.spec
iscc installer/windows.iss
```

Jika `iscc` belum ada di PATH, panggil `ISCC.exe` dari folder instalasi Inno Setup. Installer dihasilkan di `dist/v1.2.3`. Installer membundel Python, dependensi aplikasi, dan `database.sql`. MySQL dijalankan terpisah.
