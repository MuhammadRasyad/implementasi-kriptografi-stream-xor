# Implementasi Kriptografi Stream XOR pada Brankas PDF

Proyek **Tugas Sesi 6 — Implementasi Kriptografi**. Aplikasi desktop **Catatan Privat** mendemonstrasikan operasi Create, Read, Update, dan Delete di MySQL dengan enkripsi simetris Stream XOR.

## Inovasi proyek

Simulasi CRUD diterapkan pada brankas dokumen. Aplikasi mengenkripsi nama, deskripsi, dan isi PDF sebelum menyimpannya di MySQL. Pengguna dapat membuka dokumen dengan password brankas dan melihat cuplikan ciphertext untuk memeriksa hasil enkripsi.

PDF juga bisa dibagikan sebagai file `.xpdf` dengan password terpisah. Penerima membuka file itu lewat aplikasi tanpa perlu akses ke MySQL pengirim.

## Menjalankan di Windows

1. Nyalakan **MySQL** di Laragon. Gunakan MySQL 8 untuk demonstrasi tugas.
2. Jalankan [installer Windows](https://github.com/MuhammadRasyad/implementasi-kriptografi-stream-xor/releases/latest). Untuk menjalankan dari kode sumber, gunakan Python 3.12 atau lebih baru dan jalankan perintah ini dari folder proyek.

   ```powershell
   py -3.12 -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   .\.venv\Scripts\python.exe app.py
   ```

3. Saat aplikasi dibuka, koneksi lokal dicoba sekali. Buka pengaturan koneksi jika MySQL memakai host, port, user, atau password berbeda. Default lokalnya `127.0.0.1:3306`, user `root`, password kosong.
4. Buat password brankas minimal 8 karakter dan ulangi untuk konfirmasi. Aplikasi menyiapkan tabel saat brankas dibuka pertama kali. Gunakan password yang sama untuk membuka PDF yang sudah tersimpan.

## Mencoba CRUD

| Aksi | Langkah |
| --- | --- |
| Tambah | Klik **Tambah PDF**, pilih file hingga 10 MiB, lalu klik **Simpan**. |
| Baca | Pilih PDF di daftar. Lihat metadata, **Lihat ciphertext**, atau ekspor salinan PDF. |
| Ubah | Edit nama atau deskripsi, atau pilih PDF pengganti, lalu simpan. |
| Hapus | Pilih PDF, klik **Hapus**, lalu konfirmasi. |

Ekspor biasa menghasilkan PDF yang dapat dibaca langsung.

## Dump MySQL

[`database.sql`](database.sql) memuat struktur tabel. Untuk impor manual dari terminal yang punya MySQL client, jalankan `mysql -u root -p` lalu gunakan perintah berikut di prompt MySQL. Hilangkan `-p` jika password MySQL kosong.

```sql
SOURCE C:/path/ke/database.sql;
```

## Cara kerja

Aplikasi menurunkan kunci dari password dan salt menggunakan scrypt. Setiap enkripsi menggunakan nonce acak dan penghitung blok. HMAC-SHA256 menghasilkan keystream, lalu operasi XOR menggabungkannya dengan data. XOR dengan keystream yang sama mengembalikan data asli setelah tag HMAC berhasil diverifikasi.

Lihat [catatan teknis](PDF_VAULT.md) untuk format data, pengujian, dan build installer.
