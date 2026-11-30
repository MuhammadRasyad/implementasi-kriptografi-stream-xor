import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, MagicMock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication, QMessageBox, QFileDialog, QDialog
from crypto import derive_key, encrypt_bytes
from sharing import pack_pdf, unpack_pdf, read_shared, MAGIC, MAX_FILE_SIZE
from pdf_database import MAX_PDF_SIZE
from pdf_app import ConnectionDialog, open_shared


class SharingTests(unittest.TestCase):
    def setUp(self):
        self.data = b"%PDF-1.7\n" + bytes(range(256))
        self.blob = pack_pdf(self.data, "Dokumen 🔐", "Rahasia", "berbagi123", "berbagi123")

    def test_roundtrip_and_randomness(self):
        meta, data = unpack_pdf(self.blob, "berbagi123")
        self.assertEqual(data, self.data)
        self.assertEqual(meta, dict(name="Dokumen 🔐", description="Rahasia"))
        other = pack_pdf(self.data, "Dokumen 🔐", "Rahasia", "berbagi123", "berbagi123")
        self.assertNotEqual(self.blob[5:21], other[5:21])
        self.assertNotEqual(self.blob[53:69], other[53:69])
        self.assertNotIn(b"Rahasia", self.blob)

    def test_wrong_password_tampering_truncation(self):
        with self.assertRaises(ValueError):
            unpack_pdf(self.blob, "wrong")
        candidates = [self.blob[:n] for n in (0, 4, 20, 68, 72, len(self.blob)-1)]
        candidates += [self.blob + b"x"]
        for index in (0, 4, 5, 21, 53, 75, len(self.blob)-1):
            changed = bytearray(self.blob)
            changed[index] ^= 1
            candidates.append(bytes(changed))
        for blob in candidates:
            with self.subTest(length=len(blob)), self.assertRaises(ValueError):
                unpack_pdf(blob, "berbagi123")

    def test_limits_and_authenticated_invalid_metadata(self):
        with self.assertRaises(ValueError):
            pack_pdf(b"%PDF-" + b"x" * MAX_PDF_SIZE, "A", "", "password", "password")
        for password, confirmation in (("short", "short"), ("password", "different")):
            with self.assertRaises(ValueError):
                pack_pdf(self.data, "A", "", password, confirmation)
        with patch("sharing.derive_key") as kdf:
            with self.assertRaises(ValueError):
                unpack_pdf(b"x" * (MAX_FILE_SIZE + 1), "password")
            kdf.assert_not_called()
        salt = b"s" * 16
        for payload in (b"", b"\xff" * 4, b'\x00\x00\x00\x02{}%PDF-'):
            blob = MAGIC + salt + encrypt_bytes(payload, derive_key("password", salt))
            with self.assertRaises(ValueError):
                unpack_pdf(blob, "password")
        with patch("sharing.json.loads") as decode:
            with self.assertRaises(ValueError):
                unpack_pdf(self.blob, "wrong")
            decode.assert_not_called()
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "large.xpdf"
            with path.open("wb") as target:
                target.truncate(MAX_FILE_SIZE + 1)
            with self.assertRaises(ValueError):
                read_shared(path, "password")


class OnboardingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def dialog(self):
        settings = MagicMock()
        settings.value.side_effect = lambda key, default: default
        with patch("pdf_app.QSettings", return_value=settings):
            return ConnectionDialog()

    def finish(self, dialog):
        dialog.worker.wait()
        self.app.processEvents()

    def test_failure_single_attempt_and_retry(self):
        with patch("pdf_app.PDFDatabase", side_effect=ValueError("Connexion indisponible")) as factory:
            dialog = self.dialog()
            dialog.auto_connect()
            self.finish(dialog)
            dialog.auto_connect()
            self.assertEqual(factory.call_count, 1)
            self.assertFalse(dialog.vault_fields.isVisible())
            self.assertFalse(dialog.advanced.isHidden())
            self.assertTrue(dialog.shared_button.isEnabled())
            dialog.connect_db()
            self.finish(dialog)
            self.assertEqual(factory.call_count, 2)
            dialog.reject()

    def test_nonlocal_never_auto_connects(self):
        with patch("pdf_app.PDFDatabase") as factory:
            dialog = self.dialog()
            dialog.host.setText("example.com")
            dialog.auto_connect()
            factory.assert_not_called()
            dialog.reject()

    def test_creation_validation_and_nonsecret_settings(self):
        with patch("pdf_app.PDFDatabase") as factory, patch.object(QMessageBox, "warning"):
            factory.return_value.initialized.return_value = False
            dialog = self.dialog()
            dialog.auto_connect()
            self.finish(dialog)
            dialog.master.setText("short")
            dialog.confirm.setText("short")
            dialog.unlock()
            factory.return_value.prepare.assert_not_called()
            factory.return_value.unlock.assert_not_called()
            self.assertEqual({call.args[0] for call in dialog.settings.setValue.call_args_list}, {"host", "port", "user"})
            dialog.reject()

    def test_offline_open_explicit_save_and_cancel(self):
        with tempfile.TemporaryDirectory() as folder:
            source, target = Path(folder)/"shared.xpdf", Path(folder)/"plain.pdf"
            data = b"%PDF-" + bytes(range(256))
            source.write_bytes(pack_pdf(data, "A", "", "password", "password"))
            with patch("pdf_app.PDFDatabase") as db, patch("pdf_app.SharingPassword") as password, patch.object(QFileDialog, "getOpenFileName", return_value=(str(source), "")), patch.object(QFileDialog, "getSaveFileName", return_value=(str(target), "")) as save, patch.object(QMessageBox, "information"), patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.No) as question:
                password.return_value.exec.return_value = QDialog.DialogCode.Accepted
                password.return_value.password.text.return_value = "password"
                open_shared(None)
                save.assert_not_called()
                self.assertFalse(target.exists())
                question.return_value = QMessageBox.StandardButton.Yes
                open_shared(None)
                self.assertEqual(target.read_bytes(), data)
                db.assert_not_called()
