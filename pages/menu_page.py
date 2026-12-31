"""Menü sayfası."""
from PyQt5 import uic
from PyQt5.QtWidgets import QWidget, QMessageBox, QTableWidgetItem


def tl(sayi):
    # 1234.5 -> ₺1.234,50
    yazi = f"{sayi:,.2f}"
    return "₺" + yazi.replace(",", "X").replace(".", ",").replace("X", ".")


class MenuPage(QWidget):
    def __init__(self, db):
        super().__init__()
        uic.loadUi("ui/menu_page.ui", self)
        self.db = db
        self.urunler = []
        self.comboDishCategory.setEditable(True)

        # Sinyaller
        self.comboMenuCategory.currentIndexChanged.connect(self.listele)
        self.lineSearchDish.textChanged.connect(self.listele)
        self.tableMenu.itemSelectionChanged.connect(self.forma_aktar)
        self.btnAddDish.clicked.connect(self.ekle)
        self.btnUpdateDish.clicked.connect(self.guncelle)
        self.btnDeleteDish.clicked.connect(self.sil)
        self.btnClearForm.clicked.connect(self.temizle)

    def refresh(self):
        kategoriler = self.db.menu_categories()
        self.kutuyu_doldur(self.comboMenuCategory, ["Tümü"] + kategoriler)
        self.kutuyu_doldur(self.comboDishCategory, kategoriler)
        self.listele()

    def kutuyu_doldur(self, kutu, liste):
        # listeyi yenile, seçili olan kalsın
        eski = kutu.currentText()
        kutu.blockSignals(True)
        kutu.clear()
        kutu.addItems(liste)
        if eski != "":
            kutu.setCurrentText(eski)
        kutu.blockSignals(False)

    def listele(self):
        kategori = self.comboMenuCategory.currentText()
        self.urunler = self.db.menu_list(kategori, self.lineSearchDish.text())

        self.tableMenu.setRowCount(0)
        self.tableMenu.setRowCount(len(self.urunler))
        for satir, u in enumerate(self.urunler):
            satista = "Evet" if u["available"] else "Hayır"
            degerler = [str(satir + 1), u["name"], u["category"], tl(u["price"]), satista]
            for sutun, deger in enumerate(degerler):
                self.tableMenu.setItem(satir, sutun, QTableWidgetItem(deger))

    def secili_urun(self):
        satir = self.tableMenu.currentRow()
        if satir < 0:
            return None
        return self.urunler[satir]

    def forma_aktar(self):
        urun = self.secili_urun()
        if urun:
            self.lineDishName.setText(urun["name"])
            self.comboDishCategory.setCurrentText(urun["category"])
            self.doubleSpinPrice.setValue(urun["price"])
            self.plainTextDescription.setPlainText(urun.get("description", ""))
            self.checkAvailable.setChecked(urun["available"])

    def formu_oku(self):
        ad = self.lineDishName.text().strip()
        kategori = self.comboDishCategory.currentText().strip()
        fiyat = self.doubleSpinPrice.value()
        if ad == "" or kategori == "" or fiyat <= 0:
            QMessageBox.warning(self, "Pilaviza", "Ad, kategori ve fiyat (0'dan büyük) gerekli.")
            return None
        return {"name": ad, "category": kategori, "price": fiyat,
                "description": self.plainTextDescription.toPlainText().strip(),
                "available": self.checkAvailable.isChecked()}

    def ekle(self):
        urun = self.formu_oku()
        if urun is None:
            return
        if self.db.menu_exists(urun["name"]):
            QMessageBox.warning(self, "Pilaviza", "Bu isimde bir ürün zaten var.")
            return
        self.db.menu_add(urun)
        self.refresh()
        self.temizle()

    def guncelle(self):
        secili = self.secili_urun()
        if secili is None:
            QMessageBox.warning(self, "Pilaviza", "Önce tablodan güncellenecek ürünü seçin.")
            return
        yeni = self.formu_oku()
        if yeni:
            self.db.menu_update(secili["_id"], yeni)
            self.refresh()

    def sil(self):
        secili = self.secili_urun()
        if secili is None:
            QMessageBox.warning(self, "Pilaviza", "Önce silinecek ürünü seçin.")
            return
        cevap = QMessageBox.question(self, "Pilaviza", "Seçili ürün silinsin mi?")
        if cevap == QMessageBox.Yes:
            self.db.menu_delete(secili["_id"])
            self.refresh()
            self.temizle()

    def temizle(self):
        self.lineDishName.clear()
        self.doubleSpinPrice.setValue(0)
        self.plainTextDescription.clear()
        self.checkAvailable.setChecked(True)
        self.tableMenu.clearSelection()
