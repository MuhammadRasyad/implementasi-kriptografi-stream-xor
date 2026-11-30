"""Offscreen visual QA with synthetic metadata and mocked connection/settings."""
import os
import sys
from pathlib import Path
from unittest.mock import MagicMock, patch
os.environ["QT_QPA_PLATFORM"] = "offscreen"
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from PySide6.QtWidgets import QApplication
from pdf_app import ConnectionDialog, Window, STYLE

app = QApplication([])
app.setStyle("Fusion")
app.setStyleSheet(STYLE)
output = Path(__file__).resolve().parents[1] / "build" / "ui-1.2.1"
output.mkdir(exist_ok=True)
scale = os.environ.get("QT_SCALE_FACTOR", "1")
def capture(widget, label, width, height):
    widget.resize(width, height)
    widget.show()
    app.processEvents()
    assert widget.grab().save(str(output / f"{label}-{width}x{height}-scale{scale}.png"))

for width, height in ((1024, 768), (760, 560)):
    db = MagicMock()
    db.list_documents.return_value = [dict(id=1, name="Kontrak_rumah_dan_lampiran_dokumen_dengan_nama_sangat_panjang_2026_" * 3, description="Dokumen sewa rumah.\nBerlaku sampai Desember 2026.", size=246810, updated="2026-11-29 10:30:00")]
    window = Window(db)
    window.list.setCurrentRow(0)
    capture(window, "main", width, height)
    window.close()
    for state in ("first-use", "unlock", "connection-error"):
        settings = MagicMock()
        settings.value.side_effect = lambda key, default: default
        db.initialized.return_value = state == "unlock"
        with patch("pdf_app.QSettings", return_value=settings), patch("pdf_app.PDFDatabase", side_effect=ValueError("MySQL belum terhubung.") if state == "connection-error" else None, return_value=db):
            dialog = ConnectionDialog()
            dialog.auto_connect()
            dialog.worker.wait()
            app.processEvents()
            capture(dialog, state, width, height)
            dialog.reject()
print(output)
