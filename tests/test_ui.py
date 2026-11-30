"""Layout and lifecycle regressions; synthetic data, no database or settings writes."""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import threading
import unittest
from unittest.mock import MagicMock, patch
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QPushButton
from pdf_app import ConnectionDialog, Window, STYLE


class UITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.app.setStyle("Fusion")
        cls.app.setStyleSheet(STYLE)

    def dialog(self):
        settings = MagicMock()
        settings.value.side_effect = lambda key, default: default
        with patch("pdf_app.QSettings", return_value=settings):
            return ConnectionDialog()

    def test_main_sizes_long_name_and_dirty_reset(self):
        db = MagicMock()
        name = "Dokumen_tanpa_spasi_" * 10
        db.list_documents.return_value = [dict(id=1, name=name, description="Contoh", size=42, updated="2026-11-29 12:00")]
        window = Window(db)
        window.show()
        for width, height in ((1024, 768), (760, 560)):
            window.resize(width, height)
            self.app.processEvents()
            self.assertEqual((window.width(), window.height()), (width, height))
            self.assertFalse(window.splitter.childrenCollapsible())
            for b in window.findChildren(QPushButton):
                self.assertGreaterEqual(b.width(), b.sizeHint().width(), b.text())
            self.assertEqual(window.list.item(0).toolTip(), name)
        window.list.setCurrentRow(0)
        window.name.setText("Changed")
        self.assertTrue(window.dirty)
        window.set_editor()
        self.assertEqual(window.statusBar().currentMessage(), "")
        window.close()
        db.close.assert_called_once()

    def test_close_during_connection_finishes_and_closes_once(self):
        release = threading.Event()
        db = MagicMock()
        db.initialized.side_effect = lambda: release.wait(3) or True
        with patch("pdf_app.PDFDatabase", return_value=db):
            dialog = self.dialog()
            dialog.show()
            dialog.auto_connect()
            dialog.close()
            self.assertTrue(dialog.closing)
            self.assertIsNotNone(dialog.worker)
            release.set()
            dialog.worker.wait()
            self.app.processEvents()
            self.assertIsNone(dialog.worker)
            self.assertFalse(dialog.isVisible())
            db.close.assert_called_once()

    def test_enter_and_first_use_state(self):
        for is_new in (True, False):
            db = MagicMock()
            db.initialized.return_value = not is_new
            with patch("pdf_app.PDFDatabase", return_value=db):
                dialog = self.dialog()
                dialog.show()
                dialog.auto_connect()
                dialog.worker.wait()
                self.app.processEvents()
                self.assertEqual(dialog.confirm.isVisible(), is_new)
                self.assertTrue(dialog.master.hasFocus())
                dialog.master.setText("password123")
                QTest.keyClick(dialog.master, Qt.Key.Key_Return)
                if is_new:
                    db.unlock.assert_not_called()
                    self.assertTrue(dialog.confirm.hasFocus())
                    dialog.confirm.setText("password123")
                    QTest.keyClick(dialog.confirm, Qt.Key.Key_Return)
                db.unlock.assert_called_once()
                dialog.reject()
