"""Stok ve gider."""
from datetime import datetime
from PyQt5 import uic
from PyQt5.QtWidgets import QWidget, QMessageBox, QTableWidgetItem


def tl(sayi):
    # 1234.5 -> ₺1.234,50
    yazi = f"{sayi:,.2f}"
    return "₺" + yazi.replace(",", "X").replace(".", ",").replace("X", ".")


class StockPage(QWidget):
    def __init__(self, db):
        super().__init__()
        uic.loadUi("ui/stock_page.ui", self)
        self.db = db
        self.stoklar = []
        self.btnAddStock.clicked.connect(self.stok_ekle)
        self.btnUseStock.clicked.connect(self.stok_kullan)
        self.btnDeleteStock.clicked.connect(self.stok_sil)
        self.btnAddExpense.clicked.connect(self.gider_ekle)
        self.tableStock.itemSelectionChanged.connect(self.forma_aktar)

    def uyar(self, mesaj):
        QMessageBox.warning(self, "Pilaviza", mesaj)

    def refresh(self):
        self.stoklar = self.db.stock_list()
        satirlar = []
        for s in self.stoklar:
            satirlar.append([s["name"], f"{s['qty']:g}", s["unit"], tl(s["unit_price"]), tl(s["qty"] * s["unit_price"])])
        self.tabloyu_doldur(self.tableStock, satirlar)

        satirlar = []
        for g in self.db.expenses_list():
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

    def stok_sil(self):
        stok = self.secili_stok()
        if stok and QMessageBox.question(self, "Pilaviza", "Seçili stok kaydı silinsin mi?") == QMessageBox.Yes:
            self.db.stock_delete(stok["_id"])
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
