import sys

from PySide6.QtCore import QSettings, Qt
from PySide6.QtWidgets import (
    QApplication, QDialog, QDialogButtonBox, QFormLayout, QHBoxLayout, QLabel, QCheckBox,
    QLineEdit, QListWidget, QListWidgetItem, QMainWindow, QMessageBox,
    QPushButton, QSpinBox, QSplitter, QTextEdit, QVBoxLayout, QWidget,
)

from database import Database


class ConnectionDialog(QDialog):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Buka Catatan Privat")
        self.setMinimumWidth(440)
        self.db = None
        self.settings = QSettings("CatatanPrivat", "Desktop")
        layout = QFormLayout(self)
        intro = QLabel("1. Nyalakan MySQL di Laragon atau XAMPP yang sudah kamu pakai.\n"
                       "2. Masukkan kunci catatan, lalu klik Buka catatan.\n"
                       "Tidak perlu menyalakan Apache atau mengimpor tabel.")
        intro.setWordWrap(True)
        layout.addRow(intro)
        self.host = QLineEdit(self.settings.value("host", "127.0.0.1"))
        self.port = QSpinBox()
        self.port.setRange(1, 65535)
        self.port.setValue(int(self.settings.value("port", 3306)))
        self.user = QLineEdit(self.settings.value("user", "root"))
        self.password = QLineEdit()
        self.master = QLineEdit()
        for field in (self.password, self.master):
            field.setEchoMode(QLineEdit.EchoMode.Password)
        self.master.setPlaceholderText("Minimal 8 karakter")
        layout.addRow("Password catatan", self.master)
        show_key = QCheckBox("Tampilkan kunci")
        show_key.toggled.connect(lambda visible: self.master.setEchoMode(
            QLineEdit.EchoMode.Normal if visible else QLineEdit.EchoMode.Password))
        layout.addRow(show_key)
        advanced = QCheckBox("Pengaturan koneksi database")
        layout.addRow(advanced)
        self.connection_fields = QWidget()
        connection_layout = QFormLayout(self.connection_fields)
        connection_layout.setContentsMargins(0, 0, 0, 0)
        self.password.setPlaceholderText("Kosongkan jika belum diatur")
        for label, field in (("Host", self.host), ("Port", self.port), ("User", self.user),
                             ("Password database", self.password)):
            connection_layout.addRow(label, field)
        self.connection_fields.hide()
        advanced.toggled.connect(self.connection_fields.setVisible)
        layout.addRow(self.connection_fields)
        hint = QLabel("Pertama kali? Tentukan kunci catatan sendiri dan simpan dengan aman.\n"
                      "Sudah pernah membuka? Gunakan kunci yang sama.\n"
                      "Default: localhost:3306, user root, tanpa password database.\n"
                      "Jika koneksimu berbeda, buka pengaturan di atas.")
        hint.setWordWrap(True)
        layout.addRow(hint)
        self.open_button = QPushButton("Buka catatan")
        self.open_button.setDefault(True)
        self.open_button.clicked.connect(self.connect)
        layout.addRow(self.open_button)

    def connect(self):
        if len(self.master.text()) < 8:
            QMessageBox.warning(self, "Password terlalu pendek", "Gunakan minimal 8 karakter untuk password catatan.")
            return
        self.open_button.setEnabled(False)
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            self.db = Database(self.host.text().strip(), self.port.value(), self.user.text().strip(),
                               self.password.text(), self.master.text())
            for name, value in (("host", self.host.text()), ("port", self.port.value()), ("user", self.user.text())):
                self.settings.setValue(name, value)
            self.password.clear()
            self.master.clear()
            self.accept()
        except Exception as error:
            code = getattr(error, "errno", None)
            if code in (2002, 2003, 2005):
                message = ("Database belum bisa dijangkau.\n\n"
                           "Laragon: klik Start All atau nyalakan MySQL.\n"
                           "XAMPP: klik Start pada baris MySQL.\n"
                           "Jika sudah aktif, periksa host dan port di pengaturan koneksi.")
            elif code == 1045:
                message = ("User atau password database belum cocok.\n\n"
                           "Buka Pengaturan koneksi database dan isi sesuai Laragon/XAMPP kamu.\n"
                           "Password database berbeda dari kunci catatan.")
            elif code in (1044, 1142):
                message = "Akun database belum memiliki izin membuat atau mengakses catatan_privat. Gunakan akun yang memiliki izin tersebut."
            else:
                message = str(error)
            QMessageBox.warning(self, "Belum bisa membuka catatan", message)
        finally:
            QApplication.restoreOverrideCursor()
            self.open_button.setEnabled(True)


class Window(QMainWindow):
    def __init__(self, db):
        super().__init__()
        self.db = db
        self.current_id = None
        self.dirty = False
        self.loading = False
        self.rows = []
        self.setWindowTitle("Catatan Privat — CRUD MySQL • Stream XOR")
        self.resize(1000, 660)
        root = QWidget()
        layout = QVBoxLayout(root)
        heading = QLabel("Catatan Privat")
        heading.setStyleSheet("font-size: 26px; font-weight: 600")
        layout.addWidget(heading)
        layout.addWidget(QLabel("Catatan lokal, tersimpan terenkripsi • Simulasi CRUD MySQL dan Stream XOR"))
        splitter = QSplitter()
        left, right = QWidget(), QWidget()
        sidebar, editor = QVBoxLayout(left), QVBoxLayout(right)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Cari judul catatan…")
        self.search.textChanged.connect(self.filter)
        sidebar.addWidget(self.search)
        self.list = QListWidget()
        self.list.currentItemChanged.connect(self.select)
        sidebar.addWidget(self.list)
        new = QPushButton("+ Catatan baru")
        new.clicked.connect(self.new)
        sidebar.addWidget(new)
        self.title = QLineEdit()
        self.title.setPlaceholderText("Judul catatan")
        self.title.setMaxLength(200)
        self.body = QTextEdit()
        self.body.setAcceptRichText(False)
        self.body.setPlaceholderText("Tulis catatan di sini…")
        self.title.textChanged.connect(self.changed)
        self.body.textChanged.connect(self.changed)
        editor.addWidget(QLabel("JUDUL"))
        editor.addWidget(self.title)
        editor.addWidget(QLabel("ISI CATATAN"))
        editor.addWidget(self.body)
        actions = QHBoxLayout()
        for label, callback in (("Simpan", self.save), ("Lihat data terenkripsi", self.inspect), ("Hapus", self.delete)):
            button = QPushButton(label)
            button.clicked.connect(callback)
            actions.addWidget(button)
        editor.addLayout(actions)
        splitter.addWidget(left)
        splitter.addWidget(right)
        splitter.setSizes([300, 700])
        layout.addWidget(splitter)
        self.setCentralWidget(root)
        self.refresh()

    def changed(self):
        if not self.loading:
            self.dirty = True
            self.statusBar().showMessage("Perubahan belum disimpan")

    def discard(self):
        return not self.dirty or QMessageBox.question(
            self, "Perubahan belum disimpan", "Buang perubahan yang belum disimpan?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No) == QMessageBox.StandardButton.Yes

    def refresh(self):
        try:
            self.rows = self.db.list_notes()
            self.list.blockSignals(True)
            self.list.clear()
            for id_, data, updated, _ in self.rows:
                item = QListWidgetItem(data["title"])
                item.setData(Qt.ItemDataRole.UserRole, id_)
                item.setToolTip(f"Diperbarui: {updated}")
                self.list.addItem(item)
            self.filter()
            self.statusBar().showMessage(f"{len(self.rows)} catatan • MySQL lokal")
        except Exception as error:
            QMessageBox.warning(self, "Gagal membaca catatan", str(error))
        finally:
            self.list.blockSignals(False)

    def filter(self):
        for index in range(self.list.count()):
            item = self.list.item(index)
            item.setHidden(self.search.text().casefold() not in item.text().casefold())

    def select(self, item, previous):
        if not item:
            return
        if not self.discard():
            self.list.blockSignals(True)
            self.list.setCurrentItem(previous)
            self.list.blockSignals(False)
            return
        self.current_id = item.data(Qt.ItemDataRole.UserRole)
        data = next(row[1] for row in self.rows if row[0] == self.current_id)
        self.set_editor(data["title"], data["body"])

    def set_editor(self, title="", body=""):
        self.loading = True
        self.title.setText(title)
        self.body.setPlainText(body)
        self.loading = False
        self.dirty = False

    def new(self):
        if self.discard():
            self.current_id = None
            self.list.setCurrentRow(-1)
            self.set_editor()
            self.title.setFocus()

    def save(self):
        if not self.title.text().strip() or not self.body.toPlainText().strip():
            QMessageBox.information(self, "Lengkapi catatan", "Judul dan isi catatan wajib diisi.")
            return
        try:
            self.db.save(self.current_id, self.title.text().strip(), self.body.toPlainText())
            self.current_id = None
            self.set_editor()
            self.refresh()
            self.statusBar().showMessage("Catatan berhasil dienkripsi dan disimpan")
        except Exception as error:
            QMessageBox.warning(self, "Gagal menyimpan", str(error))

    def delete(self):
        if self.current_id is None:
            return
        if QMessageBox.question(self, "Hapus catatan", "Hapus catatan ini secara permanen?",
                                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                QMessageBox.StandardButton.No) != QMessageBox.StandardButton.Yes:
            return
        try:
            self.db.delete(self.current_id)
            self.current_id = None
            self.set_editor()
            self.refresh()
        except Exception as error:
            QMessageBox.warning(self, "Gagal menghapus", str(error))

    def inspect(self):
        row = next((row for row in self.rows if row[0] == self.current_id), None)
        if row is None:
            QMessageBox.information(self, "Pilih catatan", "Pilih catatan yang sudah disimpan terlebih dahulu.")
            return
        dialog = QDialog(self)
        dialog.setWindowTitle("Data di MySQL — bukan teks asli")
        dialog.resize(650, 400)
        layout = QVBoxLayout(dialog)
        layout.addWidget(QLabel("Format payload: tag HMAC (32 byte) + nonce (16 byte) + ciphertext\n"
                                "Representasi hex dari kolom notes.payload:"))
        text = QTextEdit()
        text.setReadOnly(True)
        text.setPlainText(row[3].hex())
        layout.addWidget(text)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(dialog.reject)
        layout.addWidget(buttons)
        dialog.exec()

    def closeEvent(self, event):
        if self.discard():
            self.db.connection.close()
            event.accept()
        else:
            event.ignore()


def main():
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setStyleSheet("QLineEdit, QTextEdit, QListWidget {padding: 8px;} QPushButton {padding: 9px 14px;}"
                       "QMainWindow {background: #f5f6f8; color: #202936;}")
    connection = ConnectionDialog()
    if connection.exec() == QDialog.DialogCode.Accepted:
        window = Window(connection.db)
        window.show()
        sys.exit(app.exec())


if __name__ == "__main__":
    from pdf_app import main as pdf_main
    sys.exit(pdf_main())
