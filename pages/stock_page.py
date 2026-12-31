"""Stok ve gider."""
from datetime import datetime
from PyQt5 import uic
from PyQt5.QtWidgets import (QWidget, QMessageBox, QTableWidgetItem, QDialog, QDialogButtonBox,
                             QFormLayout, QLineEdit, QComboBox, QDoubleSpinBox)


def tl(sayi):
    # 1234.5 -> ₺1.234,50
    yazi = f"{sayi:,.2f}"
    return "₺" + yazi.replace(",", "X").replace(".", ",").replace("X", ".")


def sayi_kutusu(deger, en_cok, on_ek=""):
    kutu = QDoubleSpinBox()
    kutu.setMaximum(en_cok)
    kutu.setPrefix(on_ek)
    kutu.setValue(deger)
    return kutu


class DuzenleDialog(QDialog):
    """Seçilen kaydı düzeltmek için küçük pencere."""

    def __init__(self, ust, baslik, alanlar):
        super().__init__(ust)
        self.setWindowTitle(baslik)
        self.setMinimumWidth(380)
        duzen = QFormLayout(self)
        for etiket, kutu in alanlar:
            duzen.addRow(etiket, kutu)
        butonlar = QDialogButtonBox()
        kaydet = butonlar.addButton("Güncelle", QDialogButtonBox.AcceptRole)
        kaydet.setProperty("class", "primary")
        vazgec = butonlar.addButton("Vazgeç", QDialogButtonBox.RejectRole)
        vazgec.setProperty("class", "secondary")
        butonlar.accepted.connect(self.accept)
        butonlar.rejected.connect(self.reject)
        duzen.addRow(butonlar)


class StockPage(QWidget):
    def __init__(self, db):
        super().__init__()
        uic.loadUi("ui/stock_page.ui", self)
        self.db = db
        self.stoklar = []
        self.giderler = []
        self.btnAddStock.clicked.connect(self.stok_ekle)
        self.btnUseStock.clicked.connect(self.stok_kullan)
        self.btnDeleteStock.clicked.connect(self.stok_sil)
        self.btnAddExpense.clicked.connect(self.gider_ekle)
        self.tableStock.itemSelectionChanged.connect(self.forma_aktar)
        self.btnEditStock.clicked.connect(self.stok_duzenle)
        self.btnEditExpense.clicked.connect(self.gider_duzenle)
        self.btnDeleteExpense.clicked.connect(self.gider_sil)
        self.tableStock.cellDoubleClicked.connect(lambda *_: self.stok_duzenle())
        self.tableExpensesAll.cellDoubleClicked.connect(lambda *_: self.gider_duzenle())

    def uyar(self, mesaj):
        QMessageBox.warning(self, "Pilaviza", mesaj)

    def onayla(self, mesaj):
        kutu = QMessageBox(QMessageBox.Question, "Pilaviza", mesaj, parent=self)
        evet = kutu.addButton("Evet", QMessageBox.YesRole)
        hayir = kutu.addButton("Hayır", QMessageBox.NoRole)
        kutu.setDefaultButton(hayir)
        kutu.exec_()
        return kutu.clickedButton() == evet

    def refresh(self):
        self.stoklar = self.db.stock_list()
        satirlar = []
        for s in self.stoklar:
            satirlar.append([s["name"], f"{s['qty']:g}", s["unit"], tl(s["unit_price"]), tl(s["qty"] * s["unit_price"])])
        self.tabloyu_doldur(self.tableStock, satirlar)

        satirlar = []
        self.giderler = self.db.expenses_list()
        for g in self.giderler:
            satirlar.append([g["created_at"].strftime("%d.%m.%Y %H:%M"), g["description"], tl(g["amount"])])
        self.tabloyu_doldur(self.tableExpensesAll, satirlar)
        ay_basi = datetime.now().replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        self.labelExpenseTotal.setText("Bu ay: " + tl(self.db.expense_total(ay_basi)))

    def secili_stok(self):
        satir = self.tableStock.currentRow()
        if satir < 0:
            return None
        return self.stoklar[satir]

    def forma_aktar(self):
        stok = self.secili_stok()
        if stok:
            self.lineStockName.setText(stok["name"])
            self.comboStockUnit.setCurrentText(stok["unit"])
            self.doubleSpinStockPrice.setValue(stok["unit_price"])

    def stok_ekle(self):
        ad = self.lineStockName.text().strip()
        miktar = self.doubleSpinStockQty.value()
        if ad == "" or miktar <= 0:
            self.uyar("Ürün adı ve miktar (0'dan büyük) gerekli.")
            return
        self.db.stock_purchase(ad, miktar, self.comboStockUnit.currentText(),
                               self.doubleSpinStockPrice.value(), self.checkStockAsExpense.isChecked())
        self.lineStockName.clear()
        self.doubleSpinStockQty.setValue(0)
        self.refresh()

    def stok_kullan(self):
        stok = self.secili_stok()
        miktar = self.doubleSpinUseQty.value()
        if stok is None or miktar <= 0:
            self.uyar("Listeden bir stok seçin ve kullanılan miktarı yazın.")
            return
        if miktar > stok["qty"]:
            self.uyar("Stokta bu kadar yok.")
            return
        self.db.stock_use(stok["_id"], miktar)
        self.doubleSpinUseQty.setValue(0)
        self.refresh()

    def stok_duzenle(self):
        stok = self.secili_stok()
        if stok is None:
            self.uyar("Listeden düzeltilecek stoğu seçin.")
            return

        ad_kutu = QLineEdit(stok["name"])
        miktar_kutu = sayi_kutusu(stok["qty"], 99999)
        birim_kutu = QComboBox()
        birim_kutu.addItems([self.comboStockUnit.itemText(i) for i in range(self.comboStockUnit.count())])
        birim_kutu.setCurrentText(stok["unit"])
        fiyat_kutu = sayi_kutusu(stok["unit_price"], 99999, "₺ ")
        pencere = DuzenleDialog(self, "Stok Düzelt", [
            ("Ürün adı", ad_kutu), ("Stoktaki miktar", miktar_kutu),
            ("Birim", birim_kutu), ("Birim fiyat", fiyat_kutu)])

        while pencere.exec_() == QDialog.Accepted:
            ad = ad_kutu.text().strip()
            ayni = self.db.stock_find(ad)
            if ad == "":
                self.uyar("Ürün adı boş olamaz.")
            elif ayni and ayni["_id"] != stok["_id"]:
                self.uyar("Bu isimde başka bir stok var.")
            else:
                yeni = {"name": ad, "qty": miktar_kutu.value(),
                        "unit": birim_kutu.currentText(), "unit_price": fiyat_kutu.value()}
                self.db.stock_update(stok["_id"], yeni)
                self.alis_giderini_duzelt(stok, yeni)
                self.refresh()
                return

    def alis_giderini_duzelt(self, eski, yeni):
        """Stok düzeltilince son alışın gider kaydını da düzeltmeyi önerir."""
        fark = round(yeni["qty"] - round(eski["qty"], 2), 2)
        if (fark == 0 and yeni["unit_price"] == eski["unit_price"]
                and yeni["name"] == eski["name"] and yeni["unit"] == eski["unit"]):
            return
        giderler = self.db.stock_expenses(eski["_id"])
        if not giderler:
            return
        gider = giderler[0]
        miktar = round(gider["qty"] + fark, 2)
        if miktar <= 0:
            return
        # fiyat değişmediyse alışta ödenen fiyat korunur
        fiyat = yeni["unit_price"]
        if fiyat == eski["unit_price"]:
            fiyat = gider["amount"] / gider["qty"]
        tutar = round(miktar * fiyat, 2)
        aciklama = f"Stok alışı: {yeni['name']} ({miktar:g} {yeni['unit']})"
        if self.onayla(f"Son alışın gider kaydı da düzeltilsin mi?\n\n"
                       f"Eski: {gider['description']} = {tl(gider['amount'])}\n"
                       f"Yeni: {aciklama} = {tl(tutar)}\n\n"
                       "Yanlış girişi düzeltiyorsanız Evet, yalnızca stok sayımını "
                       "güncelliyorsanız Hayır deyin."):
            self.db.expense_update(gider["_id"], {"description": aciklama, "amount": tutar, "qty": miktar})

    def stok_sil(self):
        stok = self.secili_stok()
        if stok is None:
            self.uyar("Listeden silinecek stoğu seçin.")
            return
        if not self.onayla(f"{stok['name']} stok kaydı silinsin mi?"):
            return
        giderler = self.db.stock_expenses(stok["_id"])
        self.db.stock_delete(stok["_id"])
        if giderler:
            toplam = sum(g["amount"] for g in giderler)
            if self.onayla(f"Bu stoğa ait {len(giderler)} alış gideri var (toplam {tl(toplam)}).\n"
                           "Onlar da silinsin mi?\n\n"
                           "Stoğu yanlışlıkla girdiyseniz Evet deyin."):
                for g in giderler:
                    self.db.expense_delete(g["_id"])
        self.refresh()

    def secili_gider(self):
        satir = self.tableExpensesAll.currentRow()
        if satir < 0:
            return None
        return self.giderler[satir]

    def gider_duzenle(self):
        gider = self.secili_gider()
        if gider is None:
            self.uyar("Listeden düzeltilecek gideri seçin.")
            return
        aciklama_kutu = QLineEdit(gider["description"])
        tutar_kutu = sayi_kutusu(gider["amount"], 99999999, "₺ ")
        pencere = DuzenleDialog(self, "Gider Düzelt", [
            ("Açıklama", aciklama_kutu), ("Tutar", tutar_kutu)])
        while pencere.exec_() == QDialog.Accepted:
            aciklama = aciklama_kutu.text().strip()
            if aciklama == "" or tutar_kutu.value() <= 0:
                self.uyar("Açıklama ve tutar (0'dan büyük) gerekli.")
                continue
            self.db.expense_update(gider["_id"], {"description": aciklama, "amount": tutar_kutu.value()})
            self.refresh()
            return

    def gider_sil(self):
        gider = self.secili_gider()
        if gider is None:
            self.uyar("Listeden silinecek gideri seçin.")
            return
        if self.onayla(f"{gider['description']} ({tl(gider['amount'])}) silinsin mi?"):
            self.db.expense_delete(gider["_id"])
            self.refresh()

    def gider_ekle(self):
        aciklama = self.lineExpenseName.text().strip()
        tutar = self.doubleSpinExpense.value()
        if aciklama == "" or tutar <= 0:
            self.uyar("Açıklama ve tutar (0'dan büyük) gerekli.")
            return
        self.db.add_expense(aciklama, tutar)
        self.lineExpenseName.clear()
        self.doubleSpinExpense.setValue(0)
        self.refresh()

    def tabloyu_doldur(self, tablo, satirlar):
        tablo.setRowCount(len(satirlar))
        for i in range(len(satirlar)):
            for j in range(len(satirlar[i])):
                tablo.setItem(i, j, QTableWidgetItem(str(satirlar[i][j])))
