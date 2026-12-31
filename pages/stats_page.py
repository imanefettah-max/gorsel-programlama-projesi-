# İstatistik sayfası
from datetime import datetime, timedelta
from PyQt5 import uic
from PyQt5.QtWidgets import QWidget, QTableWidgetItem, QFrame, QHBoxLayout, QVBoxLayout, QLabel

from pages.charts import GelirGiderGrafigi, KanalGrafigi


def tl(sayi):
    # 1234.5 -> ₺1.234,50
    yazi = f"{sayi:,.2f}"
    return "₺" + yazi.replace(",", "X").replace(".", ",").replace("X", ".")


class StatsPage(QWidget):
    def __init__(self, db):
        super().__init__()
        uic.loadUi("ui/stats_page.ui", self)
        self.db = db
        self.comboPeriod.currentIndexChanged.connect(self.refresh)

        # grafik kartları, özet kartları ile tabloların arasına eklenir
        self.grafikGelirGider = GelirGiderGrafigi()
        self.grafikKanal = KanalGrafigi()
        satir = QHBoxLayout()
        satir.setSpacing(16)
        self.labelGrafik = self.kart_ekle(satir, "Gelir / Gider", self.grafikGelirGider, 5)
        self.kart_ekle(satir, "Ciro Dağılımı", self.grafikKanal, 2)
        self.layout().insertLayout(2, satir, 1)
        for tablo in [self.tableChannels, self.tableExpenses, self.listTopItems]:
            tablo.setMinimumHeight(100)   # pencere 820 piksele sığsın

    def kart_ekle(self, satir, baslik, grafik, oran):
        kart = QFrame()
        kart.setProperty("class", "card")
        duzen = QVBoxLayout(kart)
        duzen.setContentsMargins(20, 14, 20, 14)
        etiket = QLabel(baslik)
        etiket.setProperty("class", "h2")
        duzen.addWidget(etiket)
        duzen.addWidget(grafik, 1)
        satir.addWidget(kart, oran)
        return etiket

    def gunluk_veri(self, donem):
        # Bugün: son 7 gün, Bu Hafta: pazartesiden, Bu Ay: ayın 1'inden itibaren
        bugun = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
        if donem == "Bu Hafta":
            ilk = bugun - timedelta(days=bugun.weekday())
        elif donem == "Bu Ay":
            ilk = bugun.replace(day=1)
        else:
            ilk = bugun - timedelta(days=6)
        veri = []
        while ilk <= bugun:
            bilgi = self.db.stats(ilk, ilk + timedelta(days=1))
            veri.append((ilk.strftime("%d.%m"), bilgi["income"], bilgi["expense"]))
            ilk += timedelta(days=1)
        return veri

    def refresh(self):
        donem = self.comboPeriod.currentText()
        baslangic = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
        if donem == "Bu Hafta":
            baslangic = baslangic - timedelta(days=baslangic.weekday())
        elif donem == "Bu Ay":
            baslangic = baslangic.replace(day=1)

        bilgi = self.db.stats(baslangic)
        self.grafikGelirGider.ayarla(self.gunluk_veri(donem))
        self.grafikKanal.ayarla([(k, d[1]) for k, d in bilgi["channels"].items()])
        self.labelGrafik.setText("Gelir / Gider - " + ("Son 7 Gün" if donem == "Bugün" else donem))
        self.labelIncome.setText(tl(bilgi["income"]))
        self.labelExpense.setText(tl(bilgi["expense"]))
        self.labelProfit.setText(tl(bilgi["profit"]))
        self.labelOrderCount.setText(str(bilgi["count"]))

        # kartların altındaki yazılar seçilen döneme göre değişsin
        self.labelHintIncome.setText(donem.lower() + " (kurye ücreti hariç)")
        self.labelHintExpense.setText(donem.lower())

        satirlar = []
        for kanal, deger in bilgi["channels"].items():
            satirlar.append([kanal, deger[0], tl(deger[1])])
        self.tabloyu_doldur(self.tableChannels, satirlar)

        self.listTopItems.clear()
        sira = 1
        for ad, adet in bilgi["top"]:
            self.listTopItems.addItem(f"{sira}.  {ad}  -  {adet:g} adet")
            sira += 1
        if len(bilgi["top"]) == 0:
            self.listTopItems.addItem("Henüz satış yok")

        satirlar = []
        for g in self.db.expenses_list(baslangic, limit=10):
            satirlar.append([g["created_at"].strftime("%d.%m %H:%M"), g["description"], tl(g["amount"])])
        self.tabloyu_doldur(self.tableExpenses, satirlar)

    def tabloyu_doldur(self, tablo, satirlar):
        tablo.setRowCount(len(satirlar))
        for i in range(len(satirlar)):
            for j in range(len(satirlar[i])):
                tablo.setItem(i, j, QTableWidgetItem(str(satirlar[i][j])))
