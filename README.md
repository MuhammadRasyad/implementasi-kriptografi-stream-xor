# Implementasi Kriptografi Stream XOR pada Brankas PDF

Proyek **Tugas Sesi 6 — Implementasi Kriptografi**. Aplikasi desktop **Catatan Privat** mendemonstrasikan operasi Create, Read, Update, dan Delete di MySQL dengan enkripsi simetris Stream XOR.

## Inovasi proyek

Simulasi CRUD diterapkan pada brankas dokumen. Aplikasi mengenkripsi nama, deskripsi, dan isi PDF sebelum menyimpannya di MySQL. Pengguna dapat membuka dokumen dengan password brankas dan melihat cuplikan ciphertext untuk memeriksa hasil enkripsi.

PDF juga bisa dibagikan sebagai file `.xpdf` dengan password terpisah. Penerima membuka file itu lewat aplikasi tanpa perlu akses ke MySQL pengirim.

## Instal di Windows lewat PowerShell

Salin seluruh blok ini ke PowerShell. Aplikasi dipasang untuk akun Windows yang sedang dipakai. Tutup Catatan Privat dulu jika kamu sedang memperbarui versi lama.

```powershell
& {
    $setup = Join-Path $env:TEMP ('CatatanPrivat-' + [guid]::NewGuid() + '.exe')
    $url = 'https://github.com/MuhammadRasyad/implementasi-kriptografi-stream-xor/releases/latest/download/CatatanPrivat-Windows-Setup.exe'
    try {
        Invoke-WebRequest -UseBasicParsing -Uri $url -OutFile $setup -ErrorAction Stop
        $result = Start-Process -FilePath $setup -ArgumentList '/SP-','/SILENT','/NORESTART','/NOCLOSEAPPLICATIONS' -Wait -PassThru -ErrorAction Stop
        if ($result.ExitCode -ne 0) { throw "Instalasi gagal (kode $($result.ExitCode))." }
        Write-Output 'Selesai. Buka Catatan Privat dari menu Start.'
    } finally {
        if (Test-Path -LiteralPath $setup) { Remove-Item -LiteralPath $setup }
    }
}
```

Installer juga bisa diunduh dan dibuka langsung. [Unduh installer Windows](https://github.com/MuhammadRasyad/implementasi-kriptografi-stream-xor/releases/latest)

### Penggunaan pertama

1. Nyalakan **MySQL 8**, misalnya lewat Laragon. MySQL Server dipasang terpisah.
2. Buka **Catatan Privat** dari menu Start. Koneksi lokal default memakai `127.0.0.1:3306`, user `root`, dan password kosong. Gunakan pengaturan koneksi jika konfigurasinya berbeda.
3. Buat password brankas minimal 8 karakter. Aplikasi menyiapkan database dan tabel PDF ketika brankas pertama kali dibuka. Impor dump bersifat opsional.

### Menjalankan dari kode sumber

Jalankan dari folder proyek dengan Python 3.12 atau lebih baru.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

## Panduan bergambar

Ikuti nomor pada kotak merah. Screenshot memakai dokumen contoh.

### 1. Buat atau buka brankas

1. Setelah MySQL aktif, isi **Password brankas** dan **Konfirmasi**. Gunakan minimal 8 karakter.
2. Klik **Buat brankas**. Saat membuka kembali brankas, masukkan password yang sama dan klik **Buka brankas**.

![Layar pembuatan brankas dengan kotak 1 pada kolom password dan konfirmasi, lalu kotak 2 pada tombol Buat brankas.](docs/panduan/01-buat-brankas.png)

### 2. Tambah PDF

1. Klik **Tambah PDF**.
2. Klik **Pilih / ganti PDF**, lalu pilih file hingga 10 MiB.
3. Isi nama dokumen dan deskripsi jika perlu.
4. Klik **Simpan**.

![Panel tambah PDF dengan empat kotak bernomor pada tombol Tambah PDF, tombol pilih file, kolom nama dan deskripsi, serta tombol Simpan.](docs/panduan/02-tambah-pdf.png)

### 3. Baca, ubah, bagikan, atau hapus PDF

1. Pilih dokumen untuk melihat detail. Untuk mengubahnya, edit nama atau deskripsi, atau pilih file pengganti, lalu klik **Simpan**.
2. Klik **Ekspor PDF tanpa perlindungan** untuk menyimpan salinan PDF biasa.
3. Klik **Bagikan terenkripsi (.xpdf)** untuk membuat file berbagi. Tetapkan password berbagi dan sampaikan password ke penerima secara terpisah.
4. Klik **Hapus** dan konfirmasi untuk menghapus dokumen dari brankas.

Gulir panel kanan jika tombol belum terlihat. Untuk melihat hasil enkripsi, buka **Lanjutan**, lalu pilih **Lihat data terenkripsi**.

![Panel pengelolaan PDF dengan kotak 1 pada dokumen terpilih, kotak 2 pada tombol ekspor, kotak 3 pada tombol berbagi, dan kotak 4 pada tombol hapus.](docs/panduan/03-kelola-pdf.png)

## Dump MySQL

[`database.sql`](database.sql) memuat struktur tabel dan ikut terpasang di folder aplikasi. Lokasi default Windows adalah `%LOCALAPPDATA%\Programs\Catatan Privat\database.sql`. Untuk impor manual dari terminal yang punya MySQL client, jalankan `mysql -u root -p` lalu gunakan perintah berikut di prompt MySQL. Hilangkan `-p` jika password MySQL kosong.

```sql
SOURCE C:/path/ke/database.sql;
```

## Cara kerja

Aplikasi menurunkan kunci dari password dan salt menggunakan scrypt. Setiap enkripsi menggunakan nonce acak dan penghitung blok. HMAC-SHA256 menghasilkan keystream, lalu operasi XOR menggabungkannya dengan data. XOR dengan keystream yang sama mengembalikan data asli setelah tag HMAC berhasil diverifikasi.

Lihat [catatan teknis](PDF_VAULT.md) untuk format data, pengujian, dan build installer.
