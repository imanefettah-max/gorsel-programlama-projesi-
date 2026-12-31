"""Ayarlar sayfası: yöneticinin adı, kullanıcı adı ve şifresi."""
from PyQt5 import uic
from PyQt5.QtWidgets import QWidget, QMessageBox


class SettingsPage(QWidget):
    def __init__(self, db, bilgi_degisti):
        super().__init__()
        uic.loadUi("ui/settings_page.ui", self)
        self.db = db
        self.bilgi_degisti = bilgi_degisti   # sol menüdeki ismi yeniler
        self.kullanici = None                # giriş yapan yönetici
        self.btnSaveAccount.clicked.connect(self.hesabi_kaydet)
        self.btnSavePassword.clicked.connect(self.sifreyi_degistir)

    def refresh(self):
        self.lineFullName.setText(self.kullanici.get("full_name", ""))
        self.lineUser.setText(self.kullanici["username"])
        for kutu in [self.lineConfirm, self.lineOld, self.lineNew, self.lineNew2]:
            kutu.clear()

    def uyar(self, mesaj):
        QMessageBox.warning(self, "Pilaviza", mesaj)

    def bitti(self, degisen, mesaj):
        self.db.user_update(self.kullanici["_id"], degisen)
        self.kullanici.update(degisen)
        self.bilgi_degisti()
        self.refresh()
        QMessageBox.information(self, "Pilaviza", mesaj)

    def hesabi_kaydet(self):
        ad = self.lineUser.text().strip()
        if not ad:
            self.uyar("Kullanıcı adı boş olamaz.")
        elif not self.db.password_ok(self.kullanici["_id"], self.lineConfirm.text()):
            self.uyar("Mevcut şifre hatalı.")
        elif self.db.username_taken(ad, self.kullanici["_id"]):
            self.uyar("Bu kullanıcı adı başka bir hesapta kullanılıyor.")
        else:
            self.bitti({"username": ad, "full_name": self.lineFullName.text().strip()}, "Bilgiler kaydedildi.")

    def sifreyi_degistir(self):
        yeni = self.lineNew.text()
        if not self.db.password_ok(self.kullanici["_id"], self.lineOld.text()):
            self.uyar("Mevcut şifre hatalı.")
        elif len(yeni) < 4:
            self.uyar("Yeni şifre en az 4 karakter olmalı.")
        elif yeni != self.lineNew2.text():
            self.uyar("Yeni şifreler birbiriyle aynı değil.")
        else:
            self.bitti({"password": self.db.hash_password(yeni)}, "Şifre değiştirildi.")
