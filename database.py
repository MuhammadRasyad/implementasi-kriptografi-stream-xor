import json
import secrets

import mysql.connector

from crypto import decrypt, derive_key, encrypt


class Database:
    def __init__(self, host, port, user, password, master):
        self.connection = mysql.connector.connect(
            host=host, port=port, user=user, password=password, connection_timeout=5,
            autocommit=False, use_pure=True,
        )
        try:
            with self.connection.cursor() as cursor:
                cursor.execute("CREATE DATABASE IF NOT EXISTS catatan_privat CHARACTER SET utf8mb4")
                cursor.execute("USE catatan_privat")
                cursor.execute("""CREATE TABLE IF NOT EXISTS vault (
                    id TINYINT PRIMARY KEY, salt BINARY(16) NOT NULL,
                    verifier BLOB NOT NULL)""")
                cursor.execute("""CREATE TABLE IF NOT EXISTS notes (
                    id BIGINT AUTO_INCREMENT PRIMARY KEY, payload MEDIUMBLOB NOT NULL,
                    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
                    ON UPDATE CURRENT_TIMESTAMP)""")
                cursor.execute("SELECT salt, verifier FROM vault WHERE id=1")
                row = cursor.fetchone()
                salt = bytes(row[0]) if row else secrets.token_bytes(16)
                self.key = derive_key(master, salt)
                if row:
                    if decrypt(row[1], self.key) != "catatan-privat-v1":
                        raise ValueError("Kunci utama tidak cocok.")
                else:
                    cursor.execute("INSERT INTO vault VALUES (1,%s,%s)",
                                   (salt, encrypt("catatan-privat-v1", self.key)))
            self.connection.commit()
        except Exception:
            self.connection.close()
            raise

    def list_notes(self):
        with self.connection.cursor() as cursor:
            cursor.execute("SELECT id,payload,updated_at FROM notes ORDER BY updated_at DESC,id DESC")
            return [(id_, json.loads(decrypt(payload, self.key)), updated, bytes(payload))
                    for id_, payload, updated in cursor.fetchall()]

    def save(self, id_, title, body):
        payload = encrypt(json.dumps({"title": title, "body": body}, ensure_ascii=False), self.key)
        self.execute("UPDATE notes SET payload=%s WHERE id=%s" if id_ else
                     "INSERT INTO notes (payload) VALUES (%s)", (payload, id_) if id_ else (payload,))

    def delete(self, id_):
        self.execute("DELETE FROM notes WHERE id=%s", (id_,))

    def execute(self, query, params):
        try:
            with self.connection.cursor() as cursor:
                cursor.execute(query, params)
            self.connection.commit()
        except Exception:
            self.connection.rollback()
            raise
