"""Opt-in integration: connection-local TEMPORARY tables only; no persistent DDL."""
import os
import unittest
import mysql.connector
from pdf_database import PDFDatabase, SCHEMA


@unittest.skipUnless(os.environ.get("PDF_MYSQL_TEST") == "1", "Set PDF_MYSQL_TEST=1 for local temporary-table integration")
class MySQLTests(unittest.TestCase):
    def test_temporary_vault_lifecycle(self):
        db = PDFDatabase.__new__(PDFDatabase)
        db.key = None
        db.connection = mysql.connector.connect(
            host="127.0.0.1", port=int(os.environ.get("PDF_MYSQL_PORT", "3306")),
            user="root", password="", use_pure=True, database="catatan_privat",
        )
        try:
            with db.connection.cursor() as cursor:
                for statement in SCHEMA:
                    cursor.execute(statement.replace("CREATE TABLE IF NOT EXISTS", "CREATE TEMPORARY TABLE"))
            self.assertFalse(db.initialized())
            with self.assertRaises(ValueError):
                db.unlock("short", "short")
            with self.assertRaises(ValueError):
                db.unlock("password123", "mismatch")
            db.unlock("password123", "password123")
            self.assertTrue(db.initialized())
            db.key = None
            with self.assertRaises(ValueError):
                db.unlock("incorrect")
            db.unlock("password123")
            original = b"%PDF-1.7\n" + bytes(range(256))
            id_ = db.save(None, "Rahasia 🔐", "invoice", original)
            self.assertEqual(db.content(id_), original)
            self.assertEqual(db.list_documents()[0]["name"], "Rahasia 🔐")
            db.save(id_, "New name", "new description")
            self.assertEqual(db.content(id_), original)
            replacement = b"%PDF-1.4\nreplacement"
            db.save(id_, "Replaced", "description", replacement)
            self.assertEqual(db.content(id_), replacement)
            self.assertLess(len(db.preview(id_)), 500)
            with db.connection.cursor() as cursor:
                cursor.execute("SELECT metadata,content FROM pdf_documents WHERE id=%s", (id_,))
                meta, content = cursor.fetchone()
                self.assertNotIn(b"Replaced", bytes(meta))
                self.assertNotIn(replacement, bytes(content))
            db.delete(id_)
            self.assertEqual(db.list_documents(), [])
            with self.assertRaises(ValueError):
                db.content(id_)
        finally:
            db.close()
