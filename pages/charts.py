"""QPainter ile çizilen grafikler (ek kütüphane gerektirmez)."""
from PyQt5.QtCore import Qt, QRectF
from PyQt5.QtGui import QColor, QPainter, QPen, QFont
from PyQt5.QtWidgets import QWidget

GELIR, GIDER = QColor("#2E7D32"), QColor("#D4572B")
RENKLER = [QColor("#D4572B"), QColor("#6B4226"), QColor("#E3A857")]
YAZI, SOLUK, CIZGI = QColor("#2B2118"), QColor("#8A7968"), QColor("#EADFD2")


def kisa(sayi):
    return f"{sayi / 1000:g}".replace(".", ",") + " B" if sayi >= 1000 else f"{sayi:.0f}"


class Grafik(QWidget):
    def __init__(self):
        super().__init__()
        self.veri = []
        self.setMinimumHeight(160)

    def ayarla(self, veri):
        self.veri = veri
        self.update()

    def hazirla(self):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        yazi = QFont(self.font())
        yazi.setPixelSize(12)
        p.setFont(yazi)
        return p

    def gosterge(self, p, x, y, renk, metin):
        p.setPen(Qt.NoPen)
        p.setBrush(renk)
        p.drawRoundedRect(QRectF(x, y + 2, 10, 10), 3, 3)
        p.setPen(YAZI)
        p.drawText(QRectF(x + 16, y, 200, 16), Qt.AlignLeft | Qt.AlignVCenter, metin)


class GelirGiderGrafigi(Grafik):
    """veri: [(gün etiketi, gelir, gider), ...]"""

    def paintEvent(self, olay):
        p = self.hazirla()
        self.gosterge(p, 46, 0, GELIR, "Gelir")
        self.gosterge(p, 116, 0, GIDER, "Gider")
        if not self.veri:
            return
        sol, ust = 46, 28
        en = self.width() - sol - 4
        boy = self.height() - ust - 22
        en_buyuk = max([max(g, c) for _, g, c in self.veri] + [100])
        adim = 25   # eksen yuvarlak sayılarla artsın: 25, 50, 100, 250, 500...
        while adim * 4 < en_buyuk:
            adim = adim * 5 // 2 if str(adim).startswith("1") else adim * 2
        tepe = adim * 4

        for i in range(5):   # yatay çizgiler ve tutarlar
            y = ust + boy - boy * i / 4
            p.setPen(QPen(CIZGI, 1))
            p.drawLine(sol, int(y), sol + en, int(y))
            p.setPen(SOLUK)
            p.drawText(QRectF(0, y - 8, sol - 8, 16), Qt.AlignRight | Qt.AlignVCenter, kisa(tepe * i / 4))

        grup = en / len(self.veri)
        cubuk = min(grup * 0.32, 26)
        atla = 1 if len(self.veri) <= 12 else 3   # etiketler üst üste binmesin
        for i, (etiket, gelir, gider) in enumerate(self.veri):
            orta = sol + grup * (i + 0.5)
            p.setPen(Qt.NoPen)
            for x, deger, renk in [(orta - cubuk - 1, gelir, GELIR), (orta + 1, gider, GIDER)]:
                h = boy * deger / tepe
                p.setBrush(renk)
                p.drawRoundedRect(QRectF(x, ust + boy - h, cubuk, h), 3, 3)
            if i % atla == 0:
                p.setPen(SOLUK)
                p.drawText(QRectF(orta - 30, ust + boy + 4, 60, 16), Qt.AlignCenter, etiket)


class KanalGrafigi(Grafik):
    """veri: [(kanal adı, ciro), ...] halka grafik"""

    def paintEvent(self, olay):
        p = self.hazirla()
        toplam = sum(d for _, d in self.veri)
        alt = len(self.veri) * 20
        cap = max(min(self.width(), self.height() - alt - 12) - 20, 60)
        daire = QRectF((self.width() - cap) / 2, 10, cap, cap)
        aci = 90 * 16
        p.setPen(QPen(CIZGI, 20, Qt.SolidLine, Qt.FlatCap))
        p.drawEllipse(daire)
        for i, (_, deger) in enumerate(self.veri):
            if toplam:
                pay = -round(360 * 16 * deger / toplam)
                p.setPen(QPen(RENKLER[i % 3], 20, Qt.SolidLine, Qt.FlatCap))
                p.drawArc(daire, aci, pay)
                aci += pay
        if not toplam:
            p.setPen(SOLUK)
            p.drawText(daire, Qt.AlignCenter, "Satış yok")
        for i, (ad, deger) in enumerate(self.veri):
            yuzde = round(100 * deger / toplam) if toplam else 0
            self.gosterge(p, 8, self.height() - alt + i * 20, RENKLER[i % 3], f"{ad}  %{yuzde}")
