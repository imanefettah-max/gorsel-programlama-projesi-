"""Masalar sayfası."""
from PyQt5 import uic
from PyQt5.QtWidgets import QWidget, QMessageBox, QPushButton


def tl(sayi):
    # 1234.5 -> ₺1.234,50
    yazi = f"{sayi:,.2f}"
    return "₺" + yazi.replace(",", "X").replace(".", ",").replace("X", ".")


class TablesPage(QWidget):
    def __init__(self, db):
        super().__init__()
        uic.loadUi("ui/tables_page.ui", self)
        self.db = db
        self.secili_masa = 1

        # Sinyaller
        for numara in range(1, 13):
            buton = self.findChild(QPushButton, f"btnTable{numara}")
            buton.setCheckable(True)
            buton.setAutoExclusive(True)
            buton.clicked.connect(self.masa_tiklandi)
        self.btnSaveTable.clicked.connect(self.kaydet)
        self.btnFreeTable.clicked.connect(self.bosalt)
        self.btnTable1.setChecked(True)

    def refresh(self):
        renkler = {"Boş": "tablefree", "Dolu": "tableoccupied", "Rezerve": "tablereserved"}
        for masa in self.db.tables_list():
            buton = self.findChild(QPushButton, f"btnTable{masa['number']}")
            buton.setText(f"Masa {masa['number']}\n{masa['seats']} kişilik")
            buton.setProperty("class", renkler[masa["status"]])
            # rengin değişmesi için stili yeniden uygula
            buton.style().unpolish(buton)
            buton.style().polish(buton)
        self.masa_goster()

    def masa_tiklandi(self):
        buton = self.sender()   # tıklanan buton
        self.secili_masa = int(buton.objectName().replace("btnTable", ""))
        self.masa_goster()

    def masa_goster(self):
        masa = self.db.table_get(self.secili_masa)
        self.labelSelectedTable.setText(f"Masa {self.secili_masa}")
        self.spinSeats.setValue(masa["seats"])
        self.comboTableStatus.setCurrentText(masa["status"])

        siparis = self.db.active_order_for_table(self.secili_masa)
        if siparis:
            self.labelCurrentOrder.setText(f"#{siparis['no']}  -  {tl(siparis['total'])}  ({siparis['status']})")
        else:
            self.labelCurrentOrder.setText("Aktif sipariş yok")

    def kaydet(self):
        self.db.table_update(self.secili_masa, {"seats": self.spinSeats.value(),
                                                "status": self.comboTableStatus.currentText()})
        self.refresh()

    def bosalt(self):
        if self.db.active_order_for_table(self.secili_masa):
            cevap = QMessageBox.question(self, "Pilaviza", "Bu masada açık sipariş var. Yine de boşaltılsın mı?")
            if cevap != QMessageBox.Yes:
                return
        self.db.table_update(self.secili_masa, {"status": "Boş"})
        self.refresh()
