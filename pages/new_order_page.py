"""Yeni sipariş (salon)."""
from PyQt5 import uic
from PyQt5.QtWidgets import QWidget, QMessageBox, QTableWidgetItem


def tl(sayi):
    # 1234.5 -> ₺1.234,50
    yazi = f"{sayi:,.2f}"
    return "₺" + yazi.replace(",", "X").replace(".", ",").replace("X", ".")


class NewOrderPage(QWidget):
    def __init__(self, db):
        super().__init__()
        uic.loadUi("ui/new_order_page.ui", self)
        self.db = db
        self.sepet = {}      # ürün adı -> ürün bilgisi ve adedi
        self.urunler = []    # soldaki listede görünen ürünler

        self.comboCategoryFilter.currentIndexChanged.connect(self.menuyu_listele)
        self.lineSearchMenu.textChanged.connect(self.menuyu_listele)
        self.comboTable.currentIndexChanged.connect(self.masa_degisti)
        self.btnAddToOrder.clicked.connect(self.urun_ekle)
        self.tableMenuItems.doubleClicked.connect(self.urun_ekle)
        self.btnRemoveItem.clicked.connect(self.urun_cikar)
        self.btnClearOrder.clicked.connect(self.temizle)
        self.btnPlaceOrder.clicked.connect(self.siparis_ver)

    def refresh(self):
        # kategori listesini yenile, seçili olan kalsın
        eski = self.comboCategoryFilter.currentText()
        self.comboCategoryFilter.blockSignals(True)
        self.comboCategoryFilter.clear()
        self.comboCategoryFilter.addItems(["Tümü"] + self.db.menu_categories())
        self.comboCategoryFilter.setCurrentText(eski)
        self.comboCategoryFilter.blockSignals(False)

        secili_sira = self.comboTable.currentIndex()
        self.comboTable.blockSignals(True)
        self.comboTable.clear()
        for masa in self.db.tables_list():
            self.comboTable.addItem(f"Masa {masa['number']}  -  {masa['status']}", masa["number"])
        self.comboTable.setCurrentIndex(max(secili_sira, 0))
        self.comboTable.blockSignals(False)
        self.menuyu_listele()
        self.masa_degisti()
        self.sepeti_goster()

    def menuyu_listele(self):
        kategori = self.comboCategoryFilter.currentText()
        self.urunler = self.db.menu_list(kategori, self.lineSearchMenu.text(), True)
        satirlar = []
        for urun in self.urunler:
            satirlar.append([urun["name"], urun["category"], tl(urun["price"])])
        self.tabloyu_doldur(self.tableMenuItems, satirlar)

    def masa_degisti(self):
        masa_no = self.comboTable.currentData()
        yazi = f"Mevcut Sipariş - Masa {masa_no}"
        acik_siparis = self.db.active_order_for_table(masa_no)
        if acik_siparis:
            yazi += f"  (açık sipariş #{acik_siparis['no']}: ürünler buna eklenir)"
        self.labelCur.setText(yazi)

    def urun_ekle(self):
        satir = self.tableMenuItems.currentRow()
        if satir < 0:
            QMessageBox.warning(self, "Pilaviza", "Önce soldaki listeden bir ürün seçin.")
            return
        urun = self.urunler[satir]
        ad = urun["name"]
        if ad not in self.sepet:
            self.sepet[ad] = {"name": ad, "price": urun["price"], "qty": 0}
        self.sepet[ad]["qty"] += self.spinQuantity.value()
        self.spinQuantity.setValue(1)
        self.sepeti_goster()

    def urun_cikar(self):
        satir = self.tableOrderItems.currentRow()
        if satir >= 0:
            ad = list(self.sepet)[satir]
            del self.sepet[ad]
            self.sepeti_goster()

    def sepet_toplami(self):
        toplam = 0
        for urun in self.sepet.values():
            toplam += urun["price"] * urun["qty"]
        return toplam

    def sepeti_goster(self):
        satirlar = []
        for urun in self.sepet.values():
            satirlar.append([urun["name"], urun["qty"], tl(urun["price"]), tl(urun["price"] * urun["qty"])])
        self.tabloyu_doldur(self.tableOrderItems, satirlar)
        toplam = self.sepet_toplami()
        kdv = toplam * 10 / 110
        self.labelSubtotal.setText(tl(toplam - kdv))
        self.labelTax.setText(tl(kdv))
        self.labelTotal.setText(tl(toplam))

    def temizle(self):
        self.sepet = {}
        self.textNotes.clear()
        self.lineSearchMenu.clear()
        self.spinQuantity.setValue(1)
        self.sepeti_goster()

    def siparis_ver(self):
        if not self.sepet:
            QMessageBox.warning(self, "Pilaviza", "Sipariş boş. Önce ürün ekleyin.")
            return
        masa_no = self.comboTable.currentData()
        urunler = list(self.sepet.values())
        notlar = self.textNotes.toPlainText().strip()
        acik_siparis = self.db.active_order_for_table(masa_no)
        if acik_siparis:
            self.db.add_items_to_order(acik_siparis["_id"], urunler, notlar)
            siparis_no = acik_siparis["no"]
        else:
            toplam = self.sepet_toplami()
            yeni = self.db.create_order({
                "source": "Salon", "table": masa_no, "delivery": None, "customer": "", "phone": "",
                "address": "", "distance_km": None, "items": urunler, "products_total": toplam,
                "courier_fee": 0, "total": toplam, "notes": notlar, "status": "Beklemede"})
            siparis_no = yeni["no"]
        self.db.table_update(masa_no, {"status": "Dolu"})
        self.temizle()
        self.refresh()
        QMessageBox.information(self, "Pilaviza", f"Masa {masa_no} için sipariş #{siparis_no} kaydedildi.")

    def tabloyu_doldur(self, tablo, satirlar):
        tablo.setRowCount(len(satirlar))
        for i in range(len(satirlar)):
            for j in range(len(satirlar[i])):
                tablo.setItem(i, j, QTableWidgetItem(str(satirlar[i][j])))
