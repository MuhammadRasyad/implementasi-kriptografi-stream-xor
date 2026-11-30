"""Independent PDF vault. Legacy vault/notes tables are never accessed."""
import json
import secrets

import mysql.connector

from crypto import derive_key, encrypt, decrypt, encrypt_bytes, decrypt_bytes

MAX_PDF_SIZE = 10 * 1024 * 1024
SCHEMA = (
    """CREATE TABLE IF NOT EXISTS pdf_vault_config (
        id TINYINT PRIMARY KEY, salt BINARY(16) NOT NULL, verifier BLOB NOT NULL
    ) ENGINE=InnoDB""",
    """CREATE TABLE IF NOT EXISTS pdf_documents (
        id BIGINT AUTO_INCREMENT PRIMARY KEY, metadata BLOB NOT NULL,
        content MEDIUMBLOB NOT NULL, size_bytes INT UNSIGNED NOT NULL,
        updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
        ON UPDATE CURRENT_TIMESTAMP
    ) ENGINE=InnoDB""",
)


def validate_pdf(data):
    if not data or len(data) > MAX_PDF_SIZE:
        raise ValueError("PDF harus berukuran 1 byte sampai 10 MiB.")
    if not data.startswith(b"%PDF-"):
        raise ValueError("Berkas tidak memiliki signature %PDF-. Pilih berkas PDF.")


def read_pdf(path):
    with open(path, "rb") as source:
        data = source.read(MAX_PDF_SIZE + 1)
    validate_pdf(data)
    return data


class PDFDatabase:
    def __init__(self, host, port, user, password, prepare=True):
        self.key = None
        self.connection = mysql.connector.connect(
            host=host, port=port, user=user, password=password,
            connection_timeout=5, autocommit=False, use_pure=True)
        if prepare:
            try:
                self.prepare()
            except Exception:
                self.close()
                raise

    def prepare(self):
        with self.connection.cursor() as cursor:
            cursor.execute("CREATE DATABASE IF NOT EXISTS catatan_privat CHARACTER SET utf8mb4")
            cursor.execute("USE catatan_privat")
            for statement in SCHEMA:
                cursor.execute(statement)

    def initialized(self):
        with self.connection.cursor() as cursor:
            try:
                cursor.execute("SELECT id FROM catatan_privat.pdf_vault_config WHERE id=1")
            except mysql.connector.Error as error:
                if error.errno not in (1049, 1146):
                    raise
                self.connection.rollback()
                return False
            exists = cursor.fetchone() is not None
        self.connection.commit()
        return exists

    def unlock(self, password, confirmation=None):
        try:
            with self.connection.cursor() as cursor:
                cursor.execute("SELECT salt,verifier FROM pdf_vault_config WHERE id=1")
                row = cursor.fetchone()
                if row:
                    key = derive_key(password, bytes(row[0]))
                    if decrypt(row[1], key) != "pdf-vault-v1":
                        raise ValueError("Password vault tidak cocok.")
                else:
                    if len(password) < 8 or password != confirmation:
                        raise ValueError("Gunakan minimal 8 karakter dan konfirmasi yang sama.")
                    cursor.execute("SELECT COUNT(*) FROM pdf_documents")
                    if cursor.fetchone()[0]:
                        raise ValueError("Konfigurasi vault hilang. Pulihkan backup konfigurasi; data tidak diubah.")
                    salt = secrets.token_bytes(16)
                    key = derive_key(password, salt)
                    cursor.execute("INSERT INTO pdf_vault_config (id,salt,verifier) VALUES (1,%s,%s)",
                                   (salt, encrypt("pdf-vault-v1", key)))
            self.connection.commit()
            self.key = key
        except Exception:
            self.connection.rollback()
            raise

    def require_key(self):
        if self.key is None:
            raise ValueError("Buka vault terlebih dahulu.")

    def list_documents(self):
        self.require_key()
        try:
            with self.connection.cursor() as cursor:
                cursor.execute("SELECT id,metadata,size_bytes,updated_at FROM pdf_documents ORDER BY updated_at DESC,id DESC")
                return [dict(id=id_, **json.loads(decrypt(meta, self.key)), size=size, updated=str(updated))
                        for id_, meta, size, updated in cursor.fetchall()]
        finally:
            self.connection.rollback()  # End read snapshot so other windows' changes are visible.

    def save(self, id_, name, description, data=None):
        self.require_key()
        name = name.strip()
        if not name or len(name) > 200 or len(description) > 4000:
            raise ValueError("Nama wajib diisi (maks. 200 karakter); deskripsi maks. 4000 karakter.")
        if data is not None:
            validate_pdf(data)
        if id_ is None and data is None:
            raise ValueError("Pilih PDF sebelum menyimpan.")
        meta = encrypt(json.dumps(dict(name=name, description=description), ensure_ascii=False), self.key)
        try:
            with self.connection.cursor() as cursor:
                if id_ is None:
                    cursor.execute("INSERT INTO pdf_documents (metadata,content,size_bytes) VALUES (%s,%s,%s)",
                                   (meta, encrypt_bytes(data, self.key), len(data)))
                    id_ = cursor.lastrowid
                elif data is None:
                    cursor.execute("UPDATE pdf_documents SET metadata=%s WHERE id=%s", (meta, id_))
                    if not cursor.rowcount:
                        raise ValueError("Dokumen sudah tidak tersedia. Muat ulang daftar.")
                else:
                    cursor.execute("UPDATE pdf_documents SET metadata=%s,content=%s,size_bytes=%s WHERE id=%s",
                                   (meta, encrypt_bytes(data, self.key), len(data), id_))
                    if not cursor.rowcount:
                        raise ValueError("Dokumen sudah tidak tersedia. Muat ulang daftar.")
            self.connection.commit()
            return id_
        except Exception:
            self.connection.rollback()
            raise

    def content(self, id_):
        self.require_key()
        try:
            with self.connection.cursor() as cursor:
                cursor.execute("SELECT content FROM pdf_documents WHERE id=%s", (id_,))
                row = cursor.fetchone()
                if not row:
                    raise ValueError("Dokumen sudah tidak tersedia.")
                return decrypt_bytes(row[0], self.key)
        finally:
            self.connection.rollback()

    def preview(self, id_):
        self.require_key()
        try:
            with self.connection.cursor() as cursor:
                cursor.execute("SELECT LEFT(metadata,96),LEFT(content,96) FROM pdf_documents WHERE id=%s", (id_,))
                row = cursor.fetchone()
                if not row:
                    raise ValueError("Dokumen sudah tidak tersedia.")
                return "Metadata (96 byte awal):\n" + bytes(row[0]).hex() + "\n\nPDF (96 byte awal):\n" + bytes(row[1]).hex()
        finally:
            self.connection.rollback()

    def delete(self, id_):
        self.require_key()
        try:
            with self.connection.cursor() as cursor:
                cursor.execute("DELETE FROM pdf_documents WHERE id=%s", (id_,))
            self.connection.commit()
        except Exception:
            self.connection.rollback()
            raise

    def close(self):
        self.key = None
        self.connection.close()
