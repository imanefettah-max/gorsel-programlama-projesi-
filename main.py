# Pilaviza - Restoran Yönetimi
# Çalıştırmak için: python main.py
import hashlib
import os
import re
import sys
import traceback
from datetime import datetime

from PyQt5 import uic
from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QApplication, QMessageBox, QTableWidget, QHeaderView
from pymongo import MongoClient

from pages.login_page import LoginPage
from pages.new_order_page import NewOrderPage
from pages.phone_orders_page import PhoneOrdersPage
from pages.orders_page import OrdersPage
from pages.menu_page import MenuPage
from pages.tables_page import TablesPage
from pages.stock_page import StockPage
from pages.stats_page import StatsPage
from pages.report_dialog import ReportDialog
from pages.settings_page import SettingsPage

# MongoDB ayarları (Atlas kullanıyorsan adresi değiştir)
MONGO_URI = "mongodb://localhost:27017"
DB_NAME = "pilaviza"


def sifrele(sifre):
    return hashlib.sha256(sifre.encode()).hexdigest()


def ara(metin):
    # büyük/küçük harfe bakmadan arama
    return {"$regex": re.escape(metin), "$options": "i"}


def tarih_filtresi(baslangic, bitis):
    filtre = {}
    if baslangic and bitis:
        filtre["created_at"] = {"$gte": baslangic, "$lt": bitis}
    elif baslangic:
        filtre["created_at"] = {"$gte": baslangic}
    return filtre


# ==================== VERİTABANI ====================
class Database:
    def __init__(self):
        self.client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=5000)
        self.db = self.client[DB_NAME]
        self.users = self.db["users"]
        self.menu = self.db["menu"]
        self.tables = self.db["tables"]
        self.orders = self.db["orders"]
        self.expenses = self.db["expenses"]
        self.stock = self.db["stock"]
        self.settings = self.db["settings"]

    def baslangic_verileri(self):
        # bağlantı yoksa burada hata verir
        self.client.admin.command("ping")

        if self.users.find_one() is None:
            self.kullanici_ekle("admin", "Yönetici")
            self.kullanici_ekle("garson", "Garson")
            self.kullanici_ekle("kasiyer", "Kasiyer")

        if self.menu.find_one() is None:
            self.urun_ekle("Pilav Standart", "Pilavlar", 120)
            self.urun_ekle("Sporcu Menü", "Menüler", 190)
            self.urun_ekle("Mega Sporcu Menü", "Menüler", 260)
            self.urun_ekle("Mega Bulk", "Menüler", 320)
            self.urun_ekle("Kombo Menü", "Menüler", 210)
            self.urun_ekle("Ayran", "İçecekler", 30)
            self.urun_ekle("Kola", "İçecekler", 45)
            self.urun_ekle("Şalgam (Acılı)", "İçecekler", 35)
            self.urun_ekle("Şalgam (Acısız)", "İçecekler", 35)
            self.urun_ekle("Su", "İçecekler", 15)
            self.urun_ekle("Acılı Ayran", "İçecekler", 35)
            self.urun_ekle("Naneli Ayran", "İçecekler", 35)
            self.urun_ekle("Ekşi Ayran", "İçecekler", 35)
            self.urun_ekle("Ice Tea", "İçecekler", 45)
            self.urun_ekle("Limonata", "İçecekler", 50)
            self.urun_ekle("Soda", "İçecekler", 25)
            self.urun_ekle("Çay", "İçecekler", 20)
            self.urun_ekle("Cacık", "Ekstralar", 40)
            self.urun_ekle("Turşu", "Ekstralar", 25)

        if self.tables.find_one() is None:
            kisiler = [2, 4, 4, 6]
            for numara in range(1, 13):
                self.tables.insert_one({"number": numara, "seats": kisiler[numara % 4], "status": "Boş"})

        if self.get_settings() is None:
            tarife = [
                {"from": 0, "to": 1, "fee": 55},
                {"from": 1, "to": 2, "fee": 65},
                {"from": 2, "to": 5, "fee": 80},
                {"from": 5, "to": 10, "fee": 100},
                {"from": 10, "to": 25, "fee": 120},
            ]
            self.settings.insert_one({"_id": "main", "api_key": "", "max_km": 25, "tiers": tarife,
                                      "restaurant_address": "Yıldırım Beyazıt Mahallesi, Merkez, Kütahya"})

    # ---------- kullanıcı ve ayarlar ----------
    def kullanici_ekle(self, ad, rol):
        self.users.insert_one({"username": ad, "password": sifrele("1234"), "role": rol})

    def check_user(self, ad, sifre, rol):
        return self.users.find_one({"username": ad, "password": sifrele(sifre), "role": rol})

    def get_settings(self):
        return self.settings.find_one({"_id": "main"})

    def save_settings(self, bilgiler):
        self.settings.update_one({"_id": "main"}, {"$set": bilgiler})

    def password_ok(self, kullanici_id, sifre):
        return self.users.find_one({"_id": kullanici_id, "password": sifrele(sifre)}) is not None

    def hash_password(self, sifre):
        return sifrele(sifre)

    def username_taken(self, ad, kendi_id):
        return self.users.find_one({"username": ad, "_id": {"$ne": kendi_id}}) is not None

    def user_update(self, kullanici_id, bilgiler):
        self.users.update_one({"_id": kullanici_id}, {"$set": bilgiler})

    # ---------- menü ----------
    def urun_ekle(self, ad, kategori, fiyat):
        self.menu_add({"name": ad, "category": kategori, "price": float(fiyat),
                       "description": "", "available": True})

    def menu_list(self, kategori="Tümü", aranan="", sadece_satista=False):
        filtre = {}
        if kategori != "Tümü":
            filtre["category"] = kategori
        if aranan != "":
            filtre["name"] = ara(aranan)
        if sadece_satista:
            filtre["available"] = True
        return list(self.menu.find(filtre).sort("_id", 1))

    def menu_categories(self):
        kategoriler = []
        for urun in self.menu_list():
            if urun["category"] not in kategoriler:
                kategoriler.append(urun["category"])
        return kategoriler

    def menu_exists(self, ad):
        return self.menu.find_one({"name": {"$regex": "^" + re.escape(ad) + "$", "$options": "i"}})

    def menu_add(self, urun):
        self.menu.insert_one(urun)

    def menu_update(self, urun_id, urun):
        self.menu.update_one({"_id": urun_id}, {"$set": urun})

    def menu_delete(self, urun_id):
        self.menu.delete_one({"_id": urun_id})

    # ---------- masalar ----------
    def tables_list(self):
        return list(self.tables.find().sort("number", 1))

    def table_get(self, numara):
        return self.tables.find_one({"number": numara})

    def table_update(self, numara, bilgiler):
        self.tables.update_one({"number": numara}, {"$set": bilgiler})

    # ---------- siparişler ----------
    def create_order(self, siparis):
        son = self.orders.find_one(sort=[("no", -1)])
        if son:
            siparis["no"] = son["no"] + 1
        else:
            siparis["no"] = 1001
        siparis["created_at"] = datetime.now()
        self.orders.insert_one(siparis)
        return siparis

    def active_order_for_table(self, numara):
        kapali = ["Tamamlandı", "Teslim Edildi", "İptal"]
        return self.orders.find_one({"source": "Salon", "table": numara, "status": {"$nin": kapali}})

    def add_items_to_order(self, siparis_id, yeni_urunler, yeni_not):
        siparis = self.orders.find_one({"_id": siparis_id})
        urunler = siparis["items"]

        for yeni in yeni_urunler:
            bulundu = False
            for urun in urunler:
                if urun["name"] == yeni["name"]:
                    urun["qty"] += yeni["qty"]
                    bulundu = True
            if not bulundu:
                urunler.append(yeni)

        toplam = 0
        for urun in urunler:
            toplam += urun["price"] * urun["qty"]

        notlar = (siparis["notes"] + "\n" + yeni_not).strip()
        self.orders.update_one({"_id": siparis_id}, {"$set": {
            "items": urunler, "products_total": toplam,
            "total": toplam + siparis["courier_fee"], "notes": notlar}})

    def orders_list(self, kaynak=None, durum=None, aranan="", baslangic=None, bitis=None, limit=300):
        filtre = tarih_filtresi(baslangic, bitis)
        if kaynak:
            filtre["source"] = kaynak
        if durum:
            filtre["status"] = durum
        if aranan != "":
            metin = aranan.strip().lstrip("#")
            filtre["$or"] = [{"customer": ara(metin)}, {"phone": ara(metin)}]
            if metin.isdigit():
                filtre["$or"].append({"no": int(metin)})
        return list(self.orders.find(filtre).sort("created_at", -1).limit(limit))

    def set_order_status(self, siparis_id, durum):
        siparis = self.orders.find_one({"_id": siparis_id})
        self.orders.update_one({"_id": siparis_id}, {"$set": {"status": durum}})
        if siparis["source"] == "Salon" and durum in ["Tamamlandı", "İptal"]:
            self.table_update(siparis["table"], {"status": "Boş"})

    # ---------- gider ve stok ----------
    def add_expense(self, aciklama, tutar, tur="Diğer", ek=None):
        gider = {"description": aciklama, "amount": float(tutar),
                 "kind": tur, "created_at": datetime.now()}
        gider.update(ek or {})
        self.expenses.insert_one(gider)

    def expense_update(self, gider_id, bilgiler):
        self.expenses.update_one({"_id": gider_id}, {"$set": bilgiler})

    def expense_delete(self, gider_id):
        self.expenses.delete_one({"_id": gider_id})

    def stock_expenses(self, urun_id):
        # bu stoğa ait alış giderleri, en yenisi başta
        return list(self.expenses.find({"stock_id": urun_id}).sort("created_at", -1))

    def expenses_list(self, baslangic=None, bitis=None, limit=200):
        filtre = tarih_filtresi(baslangic, bitis)
        return list(self.expenses.find(filtre).sort("created_at", -1).limit(limit))

    def expense_total(self, baslangic, bitis=None):
        toplam = 0
        for gider in self.expenses_list(baslangic, bitis, 0):
            toplam += gider["amount"]
        return toplam

    def stock_list(self):
        return list(self.stock.find().sort("name", 1))

    def stock_find(self, ad):
        return self.stock.find_one({"name": {"$regex": "^" + re.escape(ad) + "$", "$options": "i"}})

    def stock_update(self, urun_id, bilgiler):
        self.stock.update_one({"_id": urun_id}, {"$set": bilgiler})

    def stock_purchase(self, ad, miktar, birim, fiyat, gidere_yaz):
        urun = self.stock_find(ad)
        if urun:
            self.stock.update_one({"_id": urun["_id"]},
                                  {"$inc": {"qty": miktar}, "$set": {"unit": birim, "unit_price": fiyat}})
            urun_id = urun["_id"]
        else:
            urun_id = self.stock.insert_one(
                {"name": ad, "qty": miktar, "unit": birim, "unit_price": fiyat}).inserted_id

        if gidere_yaz and miktar * fiyat > 0:
            self.add_expense(f"Stok alışı: {ad} ({miktar:g} {birim})", miktar * fiyat, "Stok",
                             {"stock_id": urun_id, "qty": miktar})

    def stock_use(self, urun_id, miktar):
        self.stock.update_one({"_id": urun_id}, {"$inc": {"qty": -miktar}})

    def stock_delete(self, urun_id):
        self.stock.delete_one({"_id": urun_id})

    # ---------- istatistik ----------
    def stats(self, baslangic, bitis=None):
        kanallar = {"Salon": [0, 0], "Telefon (Kurye)": [0, 0], "Telefon (Gel-Al)": [0, 0]}
        adetler = {}
        gelir = 0
        sayi = 0

        for siparis in self.orders_list(baslangic=baslangic, bitis=bitis, limit=0):
            if siparis["status"] == "İptal":
                continue
            sayi += 1
            if siparis["source"] == "Salon":
                kanal = "Salon"
            else:
                kanal = f"Telefon ({siparis['delivery']})"
            kanallar[kanal][0] += 1

            if siparis["status"] in ["Tamamlandı", "Teslim Edildi"]:
                kanallar[kanal][1] += siparis["products_total"]
                gelir += siparis["products_total"]

            for urun in siparis["items"]:
                adetler[urun["name"]] = adetler.get(urun["name"], 0) + urun["qty"]

        gider = self.expense_total(baslangic, bitis)
        en_cok = sorted(adetler.items(), key=lambda x: x[1], reverse=True)[:8]
        return {"income": gelir, "expense": gider, "profit": gelir - gider,
                "count": sayi, "channels": kanallar, "top": en_cok}


# ==================== ANA PENCERE ====================
class AnaPencere:
    def __init__(self, db):
        self.rol = ""
        self.win = uic.loadUi("ui/main_window.ui")
        self.win.stackedPages.removeWidget(self.win.pagePlaceholder)
        self.login = LoginPage(db, self.giris_yapildi)
        self.rapor = ReportDialog(db)

        self.sayfalar = [NewOrderPage(db), PhoneOrdersPage(db), OrdersPage(db), MenuPage(db),
                         TablesPage(db), StockPage(db), StatsPage(db),
                         SettingsPage(db, self.kullanici_yazisi)]
        for sayfa in self.sayfalar:
            self.win.stackedPages.addWidget(sayfa)
            for tablo in sayfa.findChildren(QTableWidget):
                tablo.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
                tablo.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

        # menü butonları
        self.win.btnNewOrder.clicked.connect(lambda: self.sayfa_ac(0))
        self.win.btnPhoneOrders.clicked.connect(lambda: self.sayfa_ac(1))
        self.win.btnOrders.clicked.connect(lambda: self.sayfa_ac(2))
        self.win.btnMenu.clicked.connect(lambda: self.sayfa_ac(3))
        self.win.btnTables.clicked.connect(lambda: self.sayfa_ac(4))
        self.win.btnStock.clicked.connect(lambda: self.sayfa_ac(5))
        self.win.btnStats.clicked.connect(lambda: self.sayfa_ac(6))
        self.win.btnSettings.clicked.connect(lambda: self.sayfa_ac(7))
        self.win.btnReports.clicked.connect(self.rapor_ac)
        self.win.btnLogout.clicked.connect(self.cikis_yap)

    def sayfa_ac(self, sira):
        self.win.stackedPages.setCurrentIndex(sira)
        self.sayfalar[sira].refresh()

    def rapor_ac(self):
        self.rapor.ac(self.rol)

    def giris_yapildi(self, kullanici):
        self.rol = kullanici["role"]
        self.kullanici = kullanici
        self.sayfalar[7].kullanici = kullanici
        self.kullanici_yazisi()

        yonetici = self.rol == "Yönetici"
        self.win.btnMenu.setVisible(yonetici)
        self.win.btnStock.setVisible(yonetici)
        self.win.btnStats.setVisible(yonetici)
        self.win.btnSettings.setVisible(yonetici)

        self.win.btnNewOrder.setChecked(True)
        self.sayfa_ac(0)
        self.login.hide()
        self.win.show()

    def kullanici_yazisi(self):
        ad = self.kullanici.get("full_name") or self.kullanici["username"]
        self.win.labelCurrentUser.setText(f"Giriş yapan: {ad} ({self.rol})")

    def cikis_yap(self):
        self.win.hide()
        self.login.show()


def hata_goster(tur, hata, iz):
    # beklenmeyen bir hata olursa program kapanmasın
    traceback.print_exception(tur, hata, iz)
    QMessageBox.critical(None, "Hata", str(hata))


if __name__ == "__main__":
    os.chdir(os.path.dirname(os.path.abspath(__file__)))
    app = QApplication(sys.argv)
    sys.excepthook = hata_goster

    try:
        db = Database()
        db.baslangic_verileri()
    except Exception as hata:
        QMessageBox.critical(None, "MongoDB bağlantı hatası",
                             "MongoDB'ye bağlanılamadı. MongoDB çalışıyor mu?\n\n" + str(hata))
        sys.exit()

    pencere = AnaPencere(db)
    pencere.login.show()
    sys.exit(app.exec_())
