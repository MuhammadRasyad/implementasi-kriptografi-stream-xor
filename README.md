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

## Mencoba CRUD

| Aksi | Langkah |
| --- | --- |
| Tambah | Klik **Tambah PDF**, pilih file hingga 10 MiB, lalu klik **Simpan**. |
| Baca | Pilih PDF di daftar. Lihat metadata, **Lihat ciphertext**, atau ekspor salinan PDF. |
| Ubah | Edit nama atau deskripsi, atau pilih PDF pengganti, lalu simpan. |
| Hapus | Pilih PDF, klik **Hapus**, lalu konfirmasi. |

Ekspor biasa menghasilkan PDF yang dapat dibaca langsung.

## Dump MySQL

[`database.sql`](database.sql) memuat struktur tabel dan ikut terpasang di folder aplikasi. Lokasi default Windows adalah `%LOCALAPPDATA%\Programs\Catatan Privat\database.sql`. Untuk impor manual dari terminal yang punya MySQL client, jalankan `mysql -u root -p` lalu gunakan perintah berikut di prompt MySQL. Hilangkan `-p` jika password MySQL kosong.

```sql
SOURCE C:/path/ke/database.sql;
```

## Cara kerja

Aplikasi menurunkan kunci dari password dan salt menggunakan scrypt. Setiap enkripsi menggunakan nonce acak dan penghitung blok. HMAC-SHA256 menghasilkan keystream, lalu operasi XOR menggabungkannya dengan data. XOR dengan keystream yang sama mengembalikan data asli setelah tag HMAC berhasil diverifikasi.

Lihat [catatan teknis](PDF_VAULT.md) untuk format data, pengujian, dan build installer.
