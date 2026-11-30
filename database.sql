-- Dump struktur MySQL 8.0+. Tanpa data pribadi dan tanpa kunci.
-- PDF memakai tabel dan kunci terpisah dari catatan teks.
-- Vault dibuat saat pertama kali aplikasi dibuka dengan kunci pilihan pengguna.
CREATE DATABASE IF NOT EXISTS catatan_privat CHARACTER SET utf8mb4;
USE catatan_privat;
CREATE TABLE IF NOT EXISTS vault (
  id TINYINT PRIMARY KEY,
  salt BINARY(16) NOT NULL,
  verifier BLOB NOT NULL
);
CREATE TABLE IF NOT EXISTS notes (
  id BIGINT AUTO_INCREMENT PRIMARY KEY,
  payload MEDIUMBLOB NOT NULL,
  updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS pdf_vault_config (
  id TINYINT PRIMARY KEY,
  salt BINARY(16) NOT NULL,
  verifier BLOB NOT NULL
) ENGINE=InnoDB;
CREATE TABLE IF NOT EXISTS pdf_documents (
  id BIGINT AUTO_INCREMENT PRIMARY KEY,
  metadata BLOB NOT NULL,
  content MEDIUMBLOB NOT NULL,
  size_bytes INT UNSIGNED NOT NULL,
  updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
) ENGINE=InnoDB;
