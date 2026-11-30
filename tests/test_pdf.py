import os
import unittest
import tempfile
from pathlib import Path
from unittest.mock import MagicMock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication, QMessageBox, QFileDialog
from crypto import encrypt_bytes, decrypt_bytes
from pdf_database import validate_pdf, MAX_PDF_SIZE
from pdf_app import Window, ConnectionDialog, STYLE


class BytesTests(unittest.TestCase):
    def test_binary_roundtrip(self):
        data = b"%PDF-1.7\n" + bytes(range(256)) * 20
        key = b"k" * 32
        blob = encrypt_bytes(data, key)
        self.assertEqual(decrypt_bytes(blob, key), data)
        self.assertEqual(decrypt_bytes(encrypt_bytes(b"", key), key), b"")
        self.assertNotEqual(blob, encrypt_bytes(data, key))
        for candidate, candidate_key in ((blob, b"z" * 32), (blob[:-1], key), (b"", key)):
            with self.assertRaises(ValueError):
                decrypt_bytes(candidate, candidate_key)

    def test_pdf_bounds_and_signature(self):
        validate_pdf(b"%PDF-" + b"x" * (MAX_PDF_SIZE - 5))
        for data in (b"", b"not a PDF", b"%PDF-" + b"x" * MAX_PDF_SIZE):
            with self.assertRaises(ValueError):
                validate_pdf(data)


class UISmokeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.app.setStyleSheet(STYLE)

    def setUp(self):
        self.db = MagicMock()
        self.db.list_documents.return_value = []
        self.window = Window(self.db)
        self.window.show()
        self.app.processEvents()

    def tearDown(self):
        self.window.dirty = False
        self.window.close()

    def test_empty_and_metadata_save(self):
        self.assertTrue(self.window.empty.isVisible())
        self.assertFalse(self.window.export_button.isEnabled())
        self.window.name.setText("Invoice")
        self.window.description.setPlainText("Finance")
        self.window.pending = b"%PDF-1.7"
        self.db.save.return_value = 1
        self.db.list_documents.return_value = [dict(id=1, name="Invoice", description="Finance", size=8, updated="2026-11-26")]
        self.window.save()
        self.db.save.assert_called_once_with(None, "Invoice", "Finance", b"%PDF-1.7")
        self.assertEqual(self.window.current_id, 1)
        self.window.search.setText("finance")
        self.assertFalse(self.window.list.item(0).isHidden())
        self.window.search.setText("missing")
        self.assertTrue(self.window.list.item(0).isHidden())
        self.window.name.setText("Updated")
        self.window.save()
        self.db.save.assert_called_with(1, "Updated", "Finance", None)

    def test_delete_and_export_cancel(self):
        self.window.set_editor(dict(id=1, name="A", description="", size=8, updated="now"))
        with patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.No):
            self.window.delete()
            self.window.export()
        self.db.delete.assert_not_called()
        self.db.content.assert_not_called()
        with patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.Yes):
            self.window.delete()
        self.db.delete.assert_called_once_with(1)

    def test_first_time_and_later_unlock(self):
        for exists in (False, True):
            with patch("pdf_app.PDFDatabase") as factory:
                factory.return_value.initialized.return_value = exists
                dialog = ConnectionDialog()
                dialog.connect_db()
                dialog.worker.wait()
                self.app.processEvents()
                self.assertEqual(dialog.is_new, not exists)
                dialog.master.setText("password123")
                dialog.confirm.setText("password123")
                dialog.unlock()
                factory.return_value.unlock.assert_called_once_with("password123", None if exists else "password123")
                self.assertEqual(dialog.master.text(), "")
                dialog.db.close()

    def test_failed_save_keeps_editor(self):
        self.window.name.setText("Unsaved")
        self.db.save.side_effect = ValueError("Pilih PDF sebelum menyimpan.")
        with patch.object(QMessageBox, "warning"):
            self.window.save()
        self.assertTrue(self.window.dirty)
        self.assertEqual(self.window.name.text(), "Unsaved")

    def test_export_exact_bytes_and_choose_replacement(self):
        data = b"%PDF-1.7\n" + bytes(range(256))
        with tempfile.TemporaryDirectory() as directory:
            path = str(Path(directory) / "explicit-export.pdf")
            self.window.set_editor(dict(id=3, name="Report", description="", size=len(data), updated="now"))
            self.db.content.return_value = data
            with patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.Yes), patch.object(QFileDialog, "getSaveFileName", return_value=(path, "PDF")):
                self.window.export()
            self.assertEqual(Path(path).read_bytes(), data)
            with patch.object(QFileDialog, "getOpenFileName", return_value=(path, "PDF")):
                self.window.choose()
            self.assertEqual(self.window.pending, data)
            self.assertTrue(self.window.dirty)
