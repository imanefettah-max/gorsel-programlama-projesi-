"""Kurye ayarları penceresi."""
from PyQt5 import uic
from PyQt5.QtWidgets import QDialog, QMessageBox, QTableWidgetItem


class CourierSettings(QDialog):
    def __init__(self, db):
        super().__init__()
        uic.loadUi("ui/courier_settings_dialog.ui", self)
        self.db = db
        self.btnAddTier.clicked.connect(self.satir_ekle)
        self.btnRemoveTier.clicked.connect(self.satir_sil)
        self.btnSaveCourierSettings.clicked.connect(self.kaydet)
        self.btnCancelCourierSettings.clicked.connect(self.reject)

    def bilgileri_yukle(self):
        ayarlar = self.db.get_settings()
        self.lineRestaurantAddress.setText(ayarlar["restaurant_address"])
        self.lineApiKey.setText(ayarlar["api_key"])
        self.spinMaxDistance.setValue(int(ayarlar["max_km"]))
        satirlar = []
        for kademe in ayarlar["tiers"]:
            satirlar.append([kademe["from"], kademe["to"], kademe["fee"]])
        self.tabloyu_doldur(self.tableCourierTiers, satirlar)

    def satir_ekle(self):
        tablo = self.tableCourierTiers
        satir = tablo.rowCount()
        onceki_bitis = tablo.item(satir - 1, 1).text() if satir else "0"
        tablo.setRowCount(satir + 1)
        for sutun, deger in enumerate([onceki_bitis, "", ""]):
            tablo.setItem(satir, sutun, QTableWidgetItem(deger))

    def satir_sil(self):
        satir = self.tableCourierTiers.currentRow()
        if satir >= 0:
            self.tableCourierTiers.removeRow(satir)

    def sayi_oku(self, satir, sutun):
        return float(self.tableCourierTiers.item(satir, sutun).text().replace(",", "."))

    def kaydet(self):
        kademeler = []
        try:
            for satir in range(self.tableCourierTiers.rowCount()):
                baslangic = self.sayi_oku(satir, 0)
                bitis = self.sayi_oku(satir, 1)
                ucret = self.sayi_oku(satir, 2)
                if bitis <= baslangic or ucret < 0:
                    raise ValueError
                kademeler.append({"from": baslangic, "to": bitis, "fee": ucret})
        except (ValueError, AttributeError):
            QMessageBox.warning(self, "Pilaviza",
                                "Tarifede hatalı satır var. Her satırda başlangıç < bitiş olmalı ve ücret sayı olmalı.")
            return
        kademeler.sort(key=lambda k: k["from"])
        self.db.save_settings({"restaurant_address": self.lineRestaurantAddress.text().strip(),
                               "api_key": self.lineApiKey.text().strip(),
                               "max_km": self.spinMaxDistance.value(), "tiers": kademeler})
        self.accept()

    def tabloyu_doldur(self, tablo, satirlar):
        tablo.setRowCount(len(satirlar))
        for i in range(len(satirlar)):
            for j in range(len(satirlar[i])):
                tablo.setItem(i, j, QTableWidgetItem(str(satirlar[i][j])))
