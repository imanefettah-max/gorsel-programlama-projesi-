"""Siparişler sayfası."""
from PyQt5 import uic
from PyQt5.QtWidgets import QWidget, QMessageBox, QTableWidgetItem


def tl(sayi):
    # 1234.5 -> ₺1.234,50
    yazi = f"{sayi:,.2f}"
    return "₺" + yazi.replace(",", "X").replace(".", ",").replace("X", ".")


class OrdersPage(QWidget):
    def __init__(self, db):
        super().__init__()
        uic.loadUi("ui/orders_page.ui", self)
        self.db = db
        self.siparisler = []

        self.comboStatusFilter.clear()
        self.comboStatusFilter.addItems(["Tümü", "Beklemede", "Hazırlanıyor", "Hazır", "Yolda",
                                         "Tamamlandı", "Teslim Edildi", "İptal"])

        # Sinyaller
        self.comboStatusFilter.currentIndexChanged.connect(self.refresh)
        self.lineSearchOrders.textChanged.connect(self.refresh)
        self.btnRefreshOrders.clicked.connect(self.refresh)
        self.tableOrders.itemSelectionChanged.connect(self.detay_goster)
        self.btnMarkPreparing.clicked.connect(self.hazirlaniyor_yap)
        self.btnMarkReady.clicked.connect(self.hazir_yap)
        self.btnMarkCompleted.clicked.connect(self.tamamlandi_yap)
        self.btnCancelOrder.clicked.connect(self.iptal_et)

    def refresh(self):
        durum = self.comboStatusFilter.currentText()
        if durum == "Tümü":
            durum = None
        self.siparisler = self.db.orders_list(durum=durum, aranan=self.lineSearchOrders.text())

        self.tableOrders.setRowCount(0)
        self.tableOrders.setRowCount(len(self.siparisler))
        for satir, s in enumerate(self.siparisler):
            if s["source"] == "Salon":
                yer = f"Masa {s['table']}"
            else:
                yer = s["delivery"]
            degerler = [f"#{s['no']}", yer, s["customer"] or "-", s["source"], tl(s["total"]),
                        s["status"], s["created_at"].strftime("%d.%m %H:%M")]
            for sutun, deger in enumerate(degerler):
                self.tableOrders.setItem(satir, sutun, QTableWidgetItem(deger))
        self.textOrderDetails.clear()

    def secili_siparis(self):
        satir = self.tableOrders.currentRow()
        if satir < 0:
            return None
        return self.siparisler[satir]

    def detay_goster(self):
        siparis = self.secili_siparis()
        if siparis:
            self.textOrderDetails.setPlainText(self.siparis_yazisi(siparis))

    def siparis_yazisi(self, s):
        yazi = f"Sipariş #{s['no']}  -  {s['status']}\n"
        yazi += s["created_at"].strftime("%d.%m.%Y %H:%M") + "\n"

        if s["source"] == "Salon":
            yazi += f"Masa {s['table']}\n"
        else:
            yazi += f"Telefon siparişi ({s['delivery']})\n"
            yazi += f"Müşteri: {s['customer'] or '-'}  {s['phone']}\n"
            if s["address"]:
                yazi += "Adres: " + s["address"] + "\n"

        yazi += "\n"
        for urun in s["items"]:
            yazi += f"{urun['qty']} x {urun['name']}  -  {tl(urun['price'] * urun['qty'])}\n"
        if s["courier_fee"]:
            yazi += f"Kurye ücreti: {tl(s['courier_fee'])}\n"
        yazi += f"\nToplam: {tl(s['total'])}"
        if s["notes"]:
            yazi += "\nNot: " + s["notes"]
        return yazi

    def durum_degistir(self, yeni_durum):
        siparis = self.secili_siparis()
        if siparis is None:
            QMessageBox.warning(self, "Pilaviza", "Önce listeden bir sipariş seçin.")
            return
        self.db.set_order_status(siparis["_id"], yeni_durum)
        self.refresh()

    def hazirlaniyor_yap(self):
        self.durum_degistir("Hazırlanıyor")

    def hazir_yap(self):
        self.durum_degistir("Hazır")

    def tamamlandi_yap(self):
        siparis = self.secili_siparis()
        if siparis and siparis["source"] == "Telefon":
            self.durum_degistir("Teslim Edildi")
        else:
            self.durum_degistir("Tamamlandı")

    def iptal_et(self):
        if self.secili_siparis():
            cevap = QMessageBox.question(self, "Pilaviza", "Sipariş iptal edilsin mi?")
            if cevap != QMessageBox.Yes:
                return
        self.durum_degistir("İptal")
