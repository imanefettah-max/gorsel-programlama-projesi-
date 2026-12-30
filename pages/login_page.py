"""Giriş ekranı."""
from PyQt5 import uic
from PyQt5.QtWidgets import QWidget


class LoginPage(QWidget):
    def __init__(self, db, giris_basarili):
        super().__init__()
        uic.loadUi("ui/login_page.ui", self)
        self.db = db
        self.giris_basarili = giris_basarili

        # Sinyaller
        self.btnLogin.clicked.connect(self.giris_yap)
        self.linePassword.returnPressed.connect(self.giris_yap)
        self.lineUsername.returnPressed.connect(self.giris_yap)

    def giris_yap(self):
        kullanici_adi = self.lineUsername.text().strip()
        sifre = self.linePassword.text()
        rol = self.comboRole.currentText()

        kullanici = self.db.check_user(kullanici_adi, sifre, rol)
        if kullanici:
            self.labelLoginError.clear()
            self.linePassword.clear()
            self.giris_basarili(kullanici)
        else:
            self.labelLoginError.setText("Kullanıcı adı, şifre veya rol hatalı.")
