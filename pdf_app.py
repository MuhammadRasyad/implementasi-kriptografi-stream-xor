"""PDF vault desktop interface; decrypted bytes never use temporary files."""
import re
from pathlib import Path

from PySide6.QtCore import QIODevice, QSaveFile, QSettings, Qt, QThread, Signal, QTimer
from PySide6.QtWidgets import (
    QApplication, QDialog, QDialogButtonBox, QFileDialog, QFormLayout,
    QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMainWindow,
    QMessageBox, QPushButton, QScrollArea, QSpinBox, QSplitter, QTextEdit, QVBoxLayout, QWidget,
)
from pdf_database import PDFDatabase, read_pdf
from sharing import pack_pdf, read_shared

VERSION = "1.2.3"

STYLE = """
QWidget { background: #f5f7fa; color: #243247; font-family: 'Segoe UI'; font-size: 10pt; }
QLabel#heading { font-size: 25pt; font-weight: 700; }
QLabel#muted { color: #58677b; }
QLineEdit, QTextEdit, QListWidget, QSpinBox { background: white; border: 1px solid #cbd5e1;
    border-radius: 7px; padding: 9px; selection-background-color: #dbeafe; selection-color: #172c49; }
QLineEdit:focus, QTextEdit:focus { border: 1px solid #2563eb; }
QPushButton { background: white; border: 1px solid #cbd5e1; border-radius: 7px; padding: 10px 15px; }
QPushButton:hover { background: #e8eef7; }
QPushButton#primary { background: #2563eb; color: white; border-color: #2563eb; font-weight: 600; }
QPushButton#primary:hover { background: #1d4ed8; }
QPushButton:disabled { background: #e9edf2; color: #8792a2; }
QListWidget::item { padding: 12px; border-bottom: 1px solid #edf0f5; }
QListWidget::item:selected { background: #dbeafe; color: #163c78; }
QToolTip { background: white; color: #243247; border: 1px solid #cbd5e1; }
"""


def friendly(error):
    if isinstance(error, ValueError):
        return str(error)
    code = getattr(error, "errno", None)
    if code in (2002, 2003, 2005):
        return "MySQL belum terjangkau. Nyalakan MySQL di Laragon/XAMPP lalu periksa host dan port."
    if code == 1045:
        return "User/password MySQL belum cocok. Password MySQL berbeda dari password vault."
    if code in (1044, 1142):
        return "Akun MySQL memerlukan izin CREATE, SELECT, INSERT, UPDATE, DELETE pada catatan_privat."
    if code in (1153, 2006, 2013):
        return "Koneksi terputus atau ukuran paket MySQL terlalu kecil. Periksa max_allowed_packet (disarankan 32 MiB), lalu buka ulang aplikasi."
    if isinstance(error, OSError):
        return "Berkas tidak dapat dibaca/ditulis. Periksa izin, ruang disk, dan apakah berkas sedang digunakan."
    return "Operasi belum berhasil. Periksa koneksi MySQL dan coba lagi. Data yang gagal disimpan tidak dikonfirmasi."


def button(label, callback, primary=False):
    widget = QPushButton(label)
    widget.setAutoDefault(False)
    if primary:
        widget.setObjectName("primary")
    widget.clicked.connect(callback)
    return widget


def save_file(path, data):
    target = QSaveFile(str(path))
    if not target.open(QIODevice.OpenModeFlag.WriteOnly):
        raise OSError(target.errorString())
    if target.write(data) != len(data):
        target.cancelWriting()
        raise OSError(target.errorString())
    if not target.commit():
        raise OSError(target.errorString())


class ConnectionWorker(QThread):
    def __init__(self, args, parent):
        super().__init__(parent)
        self.args, self.db, self.error, self.is_new = args, None, None, False

    def run(self):
        try:
            self.db = PDFDatabase(*self.args, prepare=False)
            self.is_new = not self.db.initialized()
        except Exception as error:
            self.error = error
            if self.db:
                self.db.close()
                self.db = None
        finally:
            self.args = None


class ConnectionDialog(QDialog):
    def __init__(self):
        super().__init__()
        self.db = None
        self.worker = None
        self.auto_attempted = False
        self.closing = False
        self.setWindowTitle(f"Catatan Privat • {VERSION}")
        self.setMinimumWidth(460)
        self.settings = QSettings("CatatanPrivat", "Desktop")
        layout = QFormLayout(self)
        intro = QLabel("Brankas PDF")
        intro.setWordWrap(True)
        layout.addRow(intro)
        self.shared_button = button("Buka .xpdf tanpa MySQL…", lambda: open_shared(self))
        self.status = QLabel("Memeriksa koneksi MySQL lokal satu kali…")
        self.status.setWordWrap(True)
        layout.addRow(self.status)
        self.advanced_button = button("Pengaturan MySQL", self.show_advanced)
        layout.addRow(self.advanced_button)
        self.advanced = QWidget()
        advanced = QFormLayout(self.advanced)
        help_text = QLabel("Nyalakan MySQL di Laragon atau XAMPP. Password MySQL berbeda dari password brankas.")
        help_text.setWordWrap(True)
        advanced.addRow(help_text)
        self.host = QLineEdit(str(self.settings.value("host", "127.0.0.1")))
        self.port = QSpinBox()
        self.port.setRange(1, 65535)
        self.port.setValue(int(self.settings.value("port", 3306)))
        self.user = QLineEdit(str(self.settings.value("user", "root")))
        self.password = QLineEdit()
        self.password.setEchoMode(QLineEdit.EchoMode.Password)
        self.password.setPlaceholderText("Default lokal: kosong")
        for label, field in (("Host", self.host), ("Port", self.port), ("User", self.user), ("Password MySQL", self.password)):
            advanced.addRow(label, field)
        self.connect_button = button("Hubungkan MySQL", self.connect_db, True)
        advanced.addRow(self.connect_button)
        layout.addRow(self.advanced)
        self.advanced.hide()
        self.vault_fields = QWidget()
        vault = QFormLayout(self.vault_fields)
        self.hint = QLabel()
        self.hint.setWordWrap(True)
        vault.addRow(self.hint)
        self.master = QLineEdit()
        self.confirm = QLineEdit()
        for field in (self.master, self.confirm):
            field.setEchoMode(QLineEdit.EchoMode.Password)
        vault.addRow("Password brankas", self.master)
        self.confirm_label = QLabel("Konfirmasi")
        vault.addRow(self.confirm_label, self.confirm)
        self.open_button = button("Buka brankas", self.unlock, True)
        self.master.returnPressed.connect(self.password_entered)
        self.confirm.returnPressed.connect(self.unlock)
        vault.addRow(self.open_button)
        layout.addRow(self.vault_fields)
        self.vault_fields.hide()
        layout.addRow(self.shared_button)
        QTimer.singleShot(0, self.auto_connect)

    def password_entered(self):
        if self.is_new:
            self.confirm.setFocus()
        else:
            self.unlock()

    def show_advanced(self):
        self.advanced.setVisible(not self.advanced.isVisible())

    def auto_connect(self):
        if self.closing or self.auto_attempted or self.worker or self.db:
            return
        self.auto_attempted = True
        if self.host.text().strip().lower() not in ("localhost", "127.0.0.1", "::1"):
            self.status.setText("Koneksi tersimpan bukan lokal. Periksa pengaturan lalu klik Hubungkan MySQL.")
            self.advanced.show()
            return
        self.connect_db()

    def connect_db(self):
        if self.closing or self.worker or self.db:
            return
        self.auto_attempted = True
        self.advanced.setEnabled(False)
        self.status.setText("Menghubungkan MySQL… Anda tetap dapat membuka .xpdf.")
        self.worker = ConnectionWorker((self.host.text().strip(), self.port.value(), self.user.text().strip(), self.password.text()), self)
        self.worker.finished.connect(self.connected)
        self.worker.start()

    def connected(self):
        worker = self.worker
        self.db, self.is_new = worker.db, worker.is_new
        self.worker = None
        worker.deleteLater()
        if self.closing:
            self.reject()
            return
        self.advanced.setEnabled(True)
        if worker.error:
            self.status.setText(friendly(worker.error))
            self.advanced.show()
        else:
            self.status.setText("Buat brankas PDF" if self.is_new else "Buka brankas PDF")
            self.hint.setText("Buat password minimal 8 karakter. Password tidak dapat dipulihkan." if self.is_new else "Masukkan password brankas Anda.")
            self.confirm.setVisible(self.is_new)
            self.confirm_label.setVisible(self.is_new)
            self.open_button.setText("Buat brankas" if self.is_new else "Buka brankas")
            self.vault_fields.show()
            for field in (self.host, self.port, self.user, self.password, self.connect_button):
                field.setEnabled(False)
            for name, value in (("host", self.host.text()), ("port", self.port.value()), ("user", self.user.text())):
                self.settings.setValue(name, value)
            self.password.clear()
            self.master.setFocus()
            self.advanced.hide()

    def unlock(self):
        try:
            if self.is_new and (len(self.master.text()) < 8 or self.master.text() != self.confirm.text()):
                raise ValueError("Gunakan minimal 8 karakter dan konfirmasi yang sama.")
            self.db.prepare()
            self.db.unlock(self.master.text(), self.confirm.text() if self.is_new else None)
            self.master.clear()
            self.confirm.clear()
            self.accept()
        except Exception as error:
            QMessageBox.warning(self, "Vault belum terbuka", friendly(error))

    def reject(self):
        self.closing = True
        if self.worker:
            self.status.setText("Menutup setelah koneksi selesai…")
            self.setEnabled(False)
            return
        if self.db:
            self.db.close()
            self.db = None
        self.master.clear()
        self.confirm.clear()
        self.password.clear()
        super().reject()

    def closeEvent(self, event):
        self.reject()
        event.ignore() if self.worker else event.accept()

    def shutdown(self):
        # Also covers application quit bypassing the dialog's close event.
        if self.worker:
            self.worker.wait()
            if self.worker.db:
                self.worker.db.close()
                self.worker.db = None


class Window(QMainWindow):
    def __init__(self, db):
        super().__init__()
        self.db, self.current_id, self.pending = db, None, None
        self.rows, self.dirty, self.loading = [], False, False
        self.setWindowTitle(f"Catatan Privat • {VERSION}")
        self.resize(1100, 740)
        self.setMinimumSize(760, 560)
        root = QWidget()
        layout = QVBoxLayout(root)
        layout.setContentsMargins(12, 12, 12, 8)
        layout.setSpacing(8)
        heading = QLabel("Brankas PDF")
        layout.addWidget(heading)
        splitter = QSplitter()
        self.splitter = splitter
        splitter.setChildrenCollapsible(False)
        left, right = QWidget(), QWidget()
        sidebar, editor = QVBoxLayout(left), QVBoxLayout(right)
        left.setMinimumWidth(220)
        right.setMinimumWidth(380)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Cari nama atau deskripsi…")
        self.search.textChanged.connect(self.filter)
        sidebar.addWidget(self.search)
        self.list = QListWidget()
        self.list.setTextElideMode(Qt.TextElideMode.ElideRight)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.list.currentItemChanged.connect(self.select)
        sidebar.addWidget(self.list)
        self.empty = QLabel()
        self.empty.setWordWrap(True)
        sidebar.addWidget(self.empty)
        sidebar.addWidget(button("Tambah PDF", self.new, True))
        sidebar.addWidget(button("Muat ulang", self.reload))
        self.name = QLineEdit()
        self.name.setMaxLength(200)
        self.name.setPlaceholderText("Contoh: Kontrak rumah 2026")
        self.description = QTextEdit()
        self.description.setAcceptRichText(False)
        self.description.setPlaceholderText("Keterangan (maks. 4.000 karakter)")
        self.description.setMinimumHeight(80)
        editor.addWidget(QLabel("Nama dokumen"))
        editor.addWidget(self.name)
        editor.addWidget(QLabel("Deskripsi"))
        editor.addWidget(self.description)
        self.details = QLabel("Dokumen baru • pilih PDF untuk memulai")
        self.details.setWordWrap(True)
        editor.addWidget(self.details)
        editor.addWidget(button("Pilih / ganti PDF…", self.choose))
        note = QLabel("PDF maks. 10 MiB")
        note.setObjectName("muted")
        note.setWordWrap(True)
        editor.addWidget(note)
        actions = QHBoxLayout()
        actions.addWidget(button("Simpan", self.save, True))
        self.export_button = button("Ekspor PDF tanpa perlindungan…", self.export)
        self.delete_button = button("Hapus", self.delete)
        actions.addWidget(self.delete_button)
        editor.addLayout(actions)
        editor.addWidget(self.export_button)
        self.share_button = button("Bagikan terenkripsi (.xpdf)…", self.share)
        editor.addWidget(self.share_button)
        editor.addWidget(button("Buka berkas berbagi .xpdf…", lambda: open_shared(self)))
        self.inspect_button = self.menuBar().addMenu("Lanjutan").addAction("Lihat data terenkripsi", self.inspect)
        splitter.addWidget(left)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        scroll.setWidget(right)
        scroll.setMinimumWidth(400)
        splitter.addWidget(scroll)
        splitter.setSizes([340, 700])
        layout.addWidget(splitter)
        self.setCentralWidget(root)
        self.name.textChanged.connect(self.changed)
        self.description.textChanged.connect(self.changed)
        self.set_editor()
        self.refresh()
        self.search.setFocus()

    def changed(self):
        if not self.loading:
            self.dirty = True
            self.statusBar().showMessage("Perubahan belum disimpan")

    def discard(self):
        return not self.dirty or QMessageBox.question(self, "Perubahan belum disimpan", "Buang perubahan yang belum disimpan?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No) == QMessageBox.StandardButton.Yes

    def set_editor(self, row=None):
        self.loading = True
        self.current_id = row["id"] if row else None
        self.pending = None
        self.name.setText(row["name"] if row else "")
        self.description.setPlainText(row["description"] if row else "")
        self.details.setText(f"{row['size'] / 1024:,.1f} KiB • Diperbarui {row['updated']}" if row else "Dokumen baru • pilih PDF untuk memulai")
        for widget in (self.export_button, self.share_button, self.delete_button, self.inspect_button):
            widget.setEnabled(row is not None)
        self.loading = False
        self.dirty = False
        self.statusBar().clearMessage()

    def refresh(self, selected=None):
        try:
            rows = self.db.list_documents()
            self.rows = rows
            self.list.blockSignals(True)
            self.list.clear()
            for row in rows:
                item = QListWidgetItem(row["name"])
                item.setToolTip(row["name"])
                item.setData(Qt.ItemDataRole.UserRole, row["id"])
                self.list.addItem(item)
                if row["id"] == selected:
                    self.list.setCurrentItem(item)
            self.filter()
            self.statusBar().showMessage(f"{len(rows)} dokumen")
        except Exception as error:
            QMessageBox.warning(self, "Gagal memuat", friendly(error))
        finally:
            self.list.blockSignals(False)

    def filter(self):
        query = self.search.text().casefold().strip()
        visible = 0
        lookup = {row["id"]: row for row in self.rows}
        for index in range(self.list.count()):
            item = self.list.item(index)
            row = lookup[item.data(Qt.ItemDataRole.UserRole)]
            hidden = query not in (row["name"] + " " + row["description"]).casefold()
            item.setHidden(hidden)
            visible += not hidden
        self.empty.setText("Belum ada PDF. Klik Tambah PDF untuk menyimpan dokumen pertama." if not self.rows else "Tidak ada dokumen yang cocok. Coba kata kunci lain.")
        self.empty.setVisible(not visible)

    def select(self, item, previous):
        if item is None:
            return
        if not self.discard():
            self.list.blockSignals(True)
            self.list.setCurrentItem(previous)
            self.list.blockSignals(False)
            return
        self.set_editor(next(row for row in self.rows if row["id"] == item.data(Qt.ItemDataRole.UserRole)))

    def new(self):
        if self.discard():
            self.list.setCurrentRow(-1)
            self.set_editor()
            self.name.setFocus()

    def reload(self):
        if self.discard():
            self.set_editor()
            self.refresh()

    def choose(self):
        path, _ = QFileDialog.getOpenFileName(self, "Pilih PDF (maks. 10 MiB)", "", "PDF (*.pdf)")
        if not path:
            return
        try:
            data = read_pdf(path)
            self.pending = data
            if not self.name.text().strip():
                self.name.setText(Path(path).stem)
            self.details.setText(f"PDF baru dipilih • {len(data) / 1024:,.1f} KiB • belum disimpan")
            self.changed()
        except Exception as error:
            QMessageBox.warning(self, "PDF belum dipilih", friendly(error))

    def save(self):
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            id_ = self.db.save(self.current_id, self.name.text(), self.description.toPlainText(), self.pending)
            self.set_editor()
            self.refresh(id_)
            row = next((row for row in self.rows if row["id"] == id_), None)
            if row:
                self.set_editor(row)
            self.statusBar().showMessage("Dokumen berhasil dienkripsi dan disimpan")
        except Exception as error:
            QMessageBox.warning(self, "Gagal menyimpan", friendly(error))
        finally:
            QApplication.restoreOverrideCursor()

    def export(self):
        if self.current_id is None:
            return
        if self.dirty:
            QMessageBox.information(self, "Simpan perubahan", "Simpan atau muat ulang sebelum mengekspor versi tersimpan.")
            return
        if QMessageBox.question(self, "Ekspor tanpa enkripsi", "PDF hasil ekspor adalah file biasa TANPA enkripsi vault. Siapa pun yang dapat mengaksesnya dapat membacanya. Lanjutkan?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No) != QMessageBox.StandardButton.Yes:
            return
        safe_name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", self.name.text()).strip(" .") or "dokumen"
        if not safe_name.lower().endswith(".pdf"):
            safe_name += ".pdf"
        path, _ = QFileDialog.getSaveFileName(self, "Ekspor PDF tanpa enkripsi", safe_name, "PDF (*.pdf)")
        if not path:
            return
        try:
            data = self.db.content(self.current_id)
            save_file(path, data)
            self.statusBar().showMessage("PDF diekspor sebagai file biasa tanpa enkripsi")
        except Exception as error:
            QMessageBox.warning(self, "Ekspor gagal", friendly(error))

    def share(self):
        if self.current_id is None:
            return
        if self.dirty:
            QMessageBox.information(self, "Simpan perubahan", "Simpan atau muat ulang sebelum membagikan versi tersimpan.")
            return
        dialog = SharingPassword(self, creating=True)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        try:
            blob = pack_pdf(self.db.content(self.current_id), self.name.text(), self.description.toPlainText(), dialog.password.text(), dialog.confirm.text())
            path, _ = QFileDialog.getSaveFileName(self, "Simpan berkas berbagi terenkripsi", "dokumen.xpdf", "Berkas berbagi (*.xpdf)")
            if path:
                if not path.lower().endswith(".xpdf"):
                    path += ".xpdf"
                save_file(path, blob)
                self.statusBar().showMessage("Berkas .xpdf tersimpan. Sampaikan password berbagi secara terpisah.")
        except Exception as error:
            QMessageBox.warning(self, "Berbagi belum berhasil", friendly(error))
        finally:
            dialog.password.clear()
            dialog.confirm.clear()

    def delete(self):
        if self.current_id is None:
            return
        if QMessageBox.question(self, "Hapus PDF", "Hapus dokumen tersimpan secara permanen? Perubahan editor juga akan dibuang.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No) != QMessageBox.StandardButton.Yes:
            return
        try:
            self.db.delete(self.current_id)
            self.set_editor()
            self.refresh()
        except Exception as error:
            QMessageBox.warning(self, "Gagal menghapus", friendly(error))

    def inspect(self):
        if self.current_id is None:
            return
        try:
            preview = self.db.preview(self.current_id)
            dialog = QDialog(self)
            dialog.setWindowTitle("Ciphertext tersimpan • preview terbatas")
            dialog.resize(640, 350)
            layout = QVBoxLayout(dialog)
            layout.addWidget(QLabel("Format: HMAC 32 byte + nonce 16 byte + ciphertext.\nPreview hex versi tersimpan, bukan seluruh PDF."))
            text = QTextEdit()
            text.setReadOnly(True)
            text.setPlainText(preview)
            layout.addWidget(text)
            buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
            buttons.rejected.connect(dialog.reject)
            layout.addWidget(buttons)
            dialog.exec()
        except Exception as error:
            QMessageBox.warning(self, "Gagal membaca ciphertext", friendly(error))

    def closeEvent(self, event):
        if self.discard():
            self.pending = None
            self.rows.clear()
            self.db.close()
            event.accept()
        else:
            event.ignore()


class SharingPassword(QDialog):
    def __init__(self, parent, creating=False):
        super().__init__(parent)
        self.creating = creating
        self.setWindowTitle("Password berbagi .xpdf")
        layout = QFormLayout(self)
        note = QLabel("Gunakan password berbagi terpisah, minimal 8 karakter.\nJangan gunakan password brankas. Kirim password secara terpisah." if creating else "Masukkan password berbagi dari pengirim, bukan password brankas.")
        note.setWordWrap(True)
        layout.addRow(note)
        self.password, self.confirm = QLineEdit(), QLineEdit()
        for field in (self.password, self.confirm):
            field.setEchoMode(QLineEdit.EchoMode.Password)
        layout.addRow("Password berbagi", self.password)
        if creating:
            layout.addRow("Konfirmasi password", self.confirm)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText("Lanjutkan")
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("Batal")
        buttons.accepted.connect(self.validate)
        buttons.rejected.connect(self.reject)
        layout.addRow(buttons)

    def validate(self):
        if self.creating and (len(self.password.text()) < 8 or self.password.text() != self.confirm.text()):
            QMessageBox.warning(self, "Periksa password", "Minimal 8 karakter dan konfirmasi harus sama.")
            return
        self.accept()


def open_shared(parent):
    path, _ = QFileDialog.getOpenFileName(parent, "Buka berkas berbagi (tanpa MySQL)", "", "Berkas berbagi (*.xpdf)")
    if not path:
        return
    dialog = SharingPassword(parent)
    if dialog.exec() != QDialog.DialogCode.Accepted:
        return
    try:
        metadata, data = read_shared(path, dialog.password.text())
        if QMessageBox.question(parent, "Simpan PDF tanpa perlindungan?", "Berkas berhasil diautentikasi. Hasil simpan adalah PDF TANPA perlindungan .xpdf. Siapa pun yang dapat mengaksesnya dapat membacanya. Simpan sekarang?", QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No) != QMessageBox.StandardButton.Yes:
            return
        target, _ = QFileDialog.getSaveFileName(parent, "Simpan PDF tanpa perlindungan", "dokumen.pdf", "PDF (*.pdf)")
        if target:
            if Path(target).resolve() == Path(path).resolve():
                raise ValueError("Pilih lokasi lain agar berkas .xpdf tidak tertimpa.")
            save_file(target, data)
            QMessageBox.information(parent, "PDF tersimpan", "PDF tanpa perlindungan telah disimpan di lokasi pilihan Anda.")
    except Exception as error:
        QMessageBox.warning(parent, "Berkas berbagi belum terbuka", friendly(error))
    finally:
        dialog.password.clear()


def main():
    import sys
    app = QApplication(sys.argv)
    app.setApplicationVersion(VERSION)
    app.setStyle("Fusion")
    app.setStyleSheet(STYLE)
    connection = ConnectionDialog()
    app.aboutToQuit.connect(connection.shutdown)
    if connection.exec() == QDialog.DialogCode.Accepted:
        window = Window(connection.db)
        window.show()
        return app.exec()
    return 0
