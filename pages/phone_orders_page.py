"""Telefon siparişleri."""
from datetime import datetime
import requests
from PyQt5 import uic
from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QApplication, QWidget, QMessageBox, QTableWidgetItem
from pages.courier_settings import CourierSettings


def tl(sayi):
    # 1234.5 -> ₺1.234,50
    yazi = f"{sayi:,.2f}"
    return "₺" + yazi.replace(",", "X").replace(".", ",").replace("X", ".")


class PhoneOrdersPage(QWidget):
    def __init__(self, db):
        super().__init__()
        uic.loadUi("ui/phone_orders_page.ui", self)
        self.db = db
        self.sepet = {}
        self.urunler = []
        self.siparisler = []
        self.adres = None     # doğrulanan adres bilgisi
        self.ayar_penceresi = CourierSettings(db)

        self.comboDeliveryType.currentIndexChanged.connect(self.teslimat_degisti)
        self.lineAddress.textEdited.connect(self.adres_degisti)
        self.btnVerifyAddress.clicked.connect(self.adresi_dogrula)
        self.lineAddress.returnPressed.connect(self.adresi_dogrula)
        self.comboPhoneCategory.currentIndexChanged.connect(self.urunleri_yukle)
        self.btnAddPhoneItem.clicked.connect(self.urun_ekle)
        self.btnRemovePhoneItem.clicked.connect(self.urun_cikar)
        self.btnClearPhone.clicked.connect(self.temizle)
        self.btnSavePhoneOrder.clicked.connect(self.kaydet)
        self.btnCourierSettings.clicked.connect(self.ayarlari_ac)
        self.btnRefreshPhone.clicked.connect(self.refresh)
        self.btnMarkOnDelivery.clicked.connect(self.yola_cikar)
        self.btnMarkDelivered.clicked.connect(self.teslim_edildi)
        self.btnCancelPhoneOrder.clicked.connect(self.iptal_et)

    def uyar(self, mesaj):
        QMessageBox.warning(self, "Pilaviza", mesaj)

    def kurye_mi(self):
        return self.comboDeliveryType.currentIndex() == 0

    def refresh(self):
        self.kutuyu_doldur(self.comboPhoneCategory, ["Tümü"] + self.db.menu_categories())
        self.urunleri_yukle()
        self.teslimat_degisti()
        self.siparisleri_listele()

    def kutuyu_doldur(self, kutu, liste):
        # listeyi yenile, seçili olan kalsın
        eski = kutu.currentText()
        kutu.blockSignals(True)
        kutu.clear()
        kutu.addItems(liste)
        kutu.setCurrentText(eski)
        kutu.blockSignals(False)

    def urunleri_yukle(self):
        kategori = self.comboPhoneCategory.currentText()
        self.urunler = self.db.menu_list(kategori, sadece_satista=True)
        yazilar = []
        for urun in self.urunler:
            yazilar.append(f"{urun['name']}  ({tl(urun['price'])})")
        self.kutuyu_doldur(self.comboPhoneItem, yazilar)

    # ---------- adres ve kurye ----------
    def adresi_sifirla(self, mesaj="Adres henüz doğrulanmadı"):
        self.adres = None
        self.labelFormattedAddress.setText(mesaj)
        self.labelDistance.setText("-")
        self.labelCourierFee.setText("-")
        self.labelZoneStatus.clear()
        self.toplamlari_yaz()

    def adres_degisti(self):
        self.adresi_sifirla()

    def teslimat_degisti(self):
        kurye = self.kurye_mi()
        self.lineAddress.setEnabled(kurye)
        self.btnVerifyAddress.setEnabled(kurye)
        if kurye:
            self.adresi_sifirla()
        else:
            self.adresi_sifirla("Gel-Al: adres ve kurye ücreti gerekmez")
            self.labelCourierFee.setText(tl(0))

    def adresi_dogrula(self):
        yazilan = self.lineAddress.text().strip()
        if yazilan == "":
            self.uyar("Önce adresi yazın.")
            return
        ayarlar = self.db.get_settings()
        anahtar = ayarlar["api_key"]
        QApplication.setOverrideCursor(Qt.WaitCursor)   # bekleme imleci
        try:
            restoran = self.adres_bul(ayarlar["restaurant_address"], anahtar)
            musteri = self.adres_bul(yazilan, anahtar)
            km = self.mesafe_bul(restoran, musteri, anahtar)
        except requests.RequestException:
            self.adresi_sifirla("İnternet bağlantısı yok veya harita servisi yanıt vermedi.")
            return
        except (ValueError, KeyError, IndexError):
            self.adresi_sifirla("Adres bulunamadı. Adresi daha net yazın veya API anahtarını kontrol edin.")
            return
        finally:
            QApplication.restoreOverrideCursor()

        tam_adres = musteri[0]
        self.adres = {"formatted": tam_adres, "km": km, "fee": None}
        self.lineAddress.setText(tam_adres)
        self.lineAddress.setCursorPosition(0)
        self.labelFormattedAddress.setText(tam_adres)
        self.ucreti_hesapla()

    def adres_bul(self, adres, anahtar):
        # sonuç: [tam adres, enlem, boylam]
        # API anahtarı varsa Google, yoksa OpenStreetMap kullanılır
        if "kütahya" not in adres.lower():
            adres += ", Kütahya, Türkiye"

        if anahtar:
            cevap = requests.get("https://maps.googleapis.com/maps/api/geocode/json",
                                 params={"address": adres, "key": anahtar, "language": "tr"}, timeout=10)
            sonuc = cevap.json()["results"][0]
            konum = sonuc["geometry"]["location"]
            return [sonuc["formatted_address"], konum["lat"], konum["lng"]]

        cevap = requests.get("https://nominatim.openstreetmap.org/search",
                             params={"q": adres, "format": "json", "limit": 1, "countrycodes": "tr"},
                             headers={"User-Agent": "PilavizaRestaurantApp/1.0"}, timeout=10)
        cevap.raise_for_status()
        sonuc = cevap.json()[0]
        return [sonuc["display_name"], float(sonuc["lat"]), float(sonuc["lon"])]

    def mesafe_bul(self, bir, iki, anahtar):
        if anahtar:
            govde = {"origin": {"location": {"latLng": {"latitude": bir[1], "longitude": bir[2]}}},
                     "destination": {"location": {"latLng": {"latitude": iki[1], "longitude": iki[2]}}},
                     "travelMode": "DRIVE"}
            basliklar = {"X-Goog-Api-Key": anahtar, "X-Goog-FieldMask": "routes.distanceMeters"}
            cevap = requests.post("https://routes.googleapis.com/directions/v2:computeRoutes",
                                  json=govde, headers=basliklar, timeout=10)
            cevap.raise_for_status()
            return cevap.json()["routes"][0]["distanceMeters"] / 1000

        url = f"https://router.project-osrm.org/route/v1/driving/{bir[2]},{bir[1]};{iki[2]},{iki[1]}"
        cevap = requests.get(url, params={"overview": "false"}, timeout=10)
        cevap.raise_for_status()
        return cevap.json()["routes"][0]["distance"] / 1000

    def ucreti_hesapla(self):
        if self.adres is None:
            return
        ayarlar = self.db.get_settings()

        # mesafeye uyan ilk tarifeyi bul, yoksa bölge dışı (None)
        ucret = None
        if self.adres["km"] <= ayarlar["max_km"]:
            for kademe in ayarlar["tiers"]:
                if self.adres["km"] <= kademe["to"]:
                    ucret = kademe["fee"]
                    break

        self.adres["fee"] = ucret
        self.labelDistance.setText(f"{self.adres['km']:.1f} km")
        if ucret is None:
            self.labelCourierFee.setText("-")
            self.labelZoneStatus.setText(f"Bölge kapalı: {ayarlar['max_km']} km üzerine teslimat yapılmıyor.")
        else:
            self.labelCourierFee.setText(tl(ucret))
            self.labelZoneStatus.setText("")
        self.toplamlari_yaz()

    def ayarlari_ac(self):
        self.ayar_penceresi.bilgileri_yukle()
        self.ayar_penceresi.exec_()
        self.ucreti_hesapla()

    def kurye_ucreti(self):
        if self.kurye_mi() and self.adres and self.adres["fee"] is not None:
            return self.adres["fee"]
        return 0

    # ---------- sepet ----------
    def urun_ekle(self):
        sira = self.comboPhoneItem.currentIndex()
        if sira < 0:
            self.uyar("Ürün seçin.")
            return
        urun = self.urunler[sira]
        ad = urun["name"]
        if ad not in self.sepet:
            self.sepet[ad] = {"name": ad, "price": urun["price"], "qty": 0}
        self.sepet[ad]["qty"] += self.spinPhoneQty.value()
        self.spinPhoneQty.setValue(1)
        self.sepeti_goster()

    def urun_cikar(self):
        satir = self.tablePhoneItems.currentRow()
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
            satirlar.append([urun["name"], urun["qty"], tl(urun["price"] * urun["qty"])])
        self.tabloyu_doldur(self.tablePhoneItems, satirlar)
        self.toplamlari_yaz()

    def toplamlari_yaz(self):
        urun_toplami = self.sepet_toplami()
        self.labelPhoneSubtotal.setText(tl(urun_toplami))
        self.labelPhoneCourier.setText(tl(self.kurye_ucreti()))
        self.labelPhoneTotal.setText(tl(urun_toplami + self.kurye_ucreti()))

    def temizle(self):
        self.sepet = {}
        self.linePhoneName.clear()
        self.linePhoneNumber.clear()
        self.lineAddress.clear()
        self.spinPhoneQty.setValue(1)
        self.teslimat_degisti()
        self.sepeti_goster()

    def kaydet(self):
        kurye = self.kurye_mi()
        telefon = self.linePhoneNumber.text().strip()
        if telefon == "":
            self.uyar("Telefon numarasını yazın.")
            return
        if not self.sepet:
            self.uyar("Sipariş boş. Ürün ekleyin.")
            return
        if kurye and self.adres is None:
            self.uyar("Önce adresi doğrulayın (📍 Doğrula).")
            return
        if kurye and self.adres["fee"] is None:
            self.uyar("Bu adres teslimat bölgesi dışında (bölge kapalı).")
            return

        teslimat, adres, km = "Gel-Al", "", None
        if kurye:
            teslimat, adres, km = "Kurye", self.adres["formatted"], self.adres["km"]
        urun_toplami = self.sepet_toplami()
        siparis = self.db.create_order({
            "source": "Telefon", "table": None, "delivery": teslimat,
            "customer": self.linePhoneName.text().strip(), "phone": telefon, "address": adres,
            "distance_km": km, "items": list(self.sepet.values()), "products_total": urun_toplami,
            "courier_fee": self.kurye_ucreti(), "total": urun_toplami + self.kurye_ucreti(),
            "notes": "", "status": "Hazırlanıyor"})
        self.temizle()
        self.siparisleri_listele()
        QMessageBox.information(self, "Pilaviza",
                                f"Telefon siparişi #{siparis['no']} kaydedildi. Siparişler sayfasında da görünür.")

    # ---------- sipariş listesi ----------
    def siparisleri_listele(self):
        self.siparisler = self.db.orders_list(kaynak="Telefon", limit=100)
        satirlar = []
        for s in self.siparisler:
            mesafe = "-"
            if s["distance_km"] is not None:
                mesafe = f"{s['distance_km']:.1f} km"
            ucret = "Gel-Al"
            if s["delivery"] == "Kurye":
                ucret = tl(s["courier_fee"])
            satirlar.append([f"#{s['no']}", s["customer"] or "-", s["phone"], mesafe, ucret,
                             tl(s["total"]), s["status"]])
        self.tabloyu_doldur(self.tablePhoneOrders, satirlar)

        gun_basi = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
        bugun = self.db.orders_list(kaynak="Telefon", baslangic=gun_basi, limit=0)
        durumlar = [s["status"] for s in bugun]
        self.labelPhoneToday.setText(str(len(bugun)))
        self.labelOnRoad.setText(str(durumlar.count("Yolda")))
        self.labelDelivered.setText(str(durumlar.count("Teslim Edildi")))

    def secili_siparis(self):
        satir = self.tablePhoneOrders.currentRow()
        if satir < 0:
            self.uyar("Önce listeden bir sipariş seçin.")
            return None
        return self.siparisler[satir]

    def durum_degistir(self, siparis, yeni_durum):
        self.db.set_order_status(siparis["_id"], yeni_durum)
        self.siparisleri_listele()

    def yola_cikar(self):
        siparis = self.secili_siparis()
        if siparis is None:
            return
        if siparis["delivery"] != "Kurye":
            self.uyar("Bu bir Gel-Al siparişi. 'Teslim Edildi' kullanın.")
            return
        self.durum_degistir(siparis, "Yolda")

    def teslim_edildi(self):
        siparis = self.secili_siparis()
        if siparis:
            self.durum_degistir(siparis, "Teslim Edildi")

    def iptal_et(self):
        siparis = self.secili_siparis()
        if siparis and QMessageBox.question(self, "Pilaviza", "Sipariş iptal edilsin mi?") == QMessageBox.Yes:
            self.durum_degistir(siparis, "İptal")

    def tabloyu_doldur(self, tablo, satirlar):
        tablo.setRowCount(len(satirlar))
        for i in range(len(satirlar)):
            for j in range(len(satirlar[i])):
                tablo.setItem(i, j, QTableWidgetItem(str(satirlar[i][j])))
