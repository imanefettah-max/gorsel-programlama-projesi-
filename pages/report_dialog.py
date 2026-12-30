# Excel rapor penceresi: rapor ve tarih aralığı seçilir, dosya kaydedilir
from datetime import datetime, time, timedelta
from PyQt5 import uic
from PyQt5.QtCore import QDate
from PyQt5.QtWidgets import QDialog, QFileDialog, QMessageBox
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

# garson ve kasiyerin alabileceği raporlar
HERKES = ["Siparişler", "Telefon siparişleri", "Masalar (güncel durum)"]
YONETICI = ["Özet (gelir / gider / kâr)", "Siparişler", "Telefon siparişleri", "Giderler",
            "Stok (güncel durum)", "Menü (güncel durum)", "Masalar (güncel durum)"]


class ReportDialog(QDialog):
    def __init__(self, db):
        super().__init__()
        uic.loadUi("ui/report_dialog.ui", self)
        self.db = db
        self.raporlar = []
        self.comboReport.currentIndexChanged.connect(self.secim_degisti)
        self.comboRange.currentIndexChanged.connect(self.secim_degisti)
        self.btnExport.clicked.connect(self.kaydet)
        self.btnClose.clicked.connect(self.reject)

    def ac(self, rol):
        if rol == "Yönetici":
            self.raporlar = YONETICI
        else:
            self.raporlar = HERKES
        self.comboReport.clear()
        self.comboReport.addItems(["Tüm raporlar"] + self.raporlar)
        self.dateFrom.setDate(QDate.currentDate())
        self.dateTo.setDate(QDate.currentDate())
        self.secim_degisti()
        self.exec_()

    def secilenler(self):
        secim = self.comboReport.currentText()
        if secim == "Tüm raporlar":
            return self.raporlar
        return [secim]

    def secim_degisti(self):
        # "güncel durum" raporlarında tarih seçilmez
        tarihli = False
        for ad in self.secilenler():
            if "güncel durum" not in ad:
                tarihli = True
        ozel = tarihli and self.comboRange.currentText() == "Tarih seç"
        self.comboRange.setEnabled(tarihli)
        self.dateFrom.setEnabled(ozel)
        self.dateTo.setEnabled(ozel)

    def tarih_araligi(self):
        # None = sınır yok
        aralik = self.comboRange.currentText()
        bugun = datetime.combine(datetime.now(), time.min)

        if aralik == "Bugün":
            return bugun, None
        if aralik == "Bu Hafta":
            return bugun - timedelta(days=bugun.weekday()), None
        if aralik == "Bu Ay":
            return bugun.replace(day=1), None
        if aralik == "Tarih seç":
            baslangic = datetime.combine(self.dateFrom.date().toPyDate(), time.min)
            bitis = datetime.combine(self.dateTo.date().toPyDate(), time.min)
            return baslangic, bitis + timedelta(days=1)   # bitiş günü dahil
        return None, None   # tüm zamanlar

    def kaydet(self):
        baslangic, bitis = self.tarih_araligi()
        if bitis and baslangic >= bitis:
            QMessageBox.warning(self, "Pilaviza", "Başlangıç tarihi bitiş tarihinden sonra olamaz.")
            return

        dosya_adi = "rapor_" + datetime.now().strftime("%Y-%m-%d_%H-%M") + ".xlsx"
        yol, _ = QFileDialog.getSaveFileName(self, "Raporu kaydet", dosya_adi, "Excel (*.xlsx)")
        if yol == "":
            return
        if not yol.lower().endswith(".xlsx"):
            yol += ".xlsx"

        try:
            self.excel_olustur(yol, baslangic, bitis)
        except OSError:
            QMessageBox.warning(self, "Pilaviza",
                                "Dosya kaydedilemedi. Aynı dosya Excel'de açıksa kapatıp tekrar deneyin.")
            return
        QMessageBox.information(self, "Pilaviza", "Rapor kaydedildi:\n" + yol)

    # ---------- excel ----------
    def excel_olustur(self, yol, baslangic, bitis):
        wb = Workbook()
        wb.remove(wb.active)   # boş gelen ilk sayfayı sil

        for ad in self.secilenler():
            if ad == "Özet (gelir / gider / kâr)":
                self.ozet_raporu(wb, baslangic, bitis)
            elif ad == "Siparişler":
                self.siparis_raporu(wb, "Siparişler", None, baslangic, bitis)
            elif ad == "Telefon siparişleri":
                self.siparis_raporu(wb, "Telefon Siparişleri", "Telefon", baslangic, bitis)
            elif ad == "Giderler":
                self.gider_raporu(wb, baslangic, bitis)
            elif ad == "Stok (güncel durum)":
                self.stok_raporu(wb)
            elif ad == "Menü (güncel durum)":
                self.menu_raporu(wb)
            else:
                self.masa_raporu(wb)

        wb.save(yol)

    def ozet_raporu(self, wb, baslangic, bitis):
        bilgi = self.db.stats(baslangic, bitis)
        satirlar = [["Gelir (tamamlanan, kurye hariç)", bilgi["income"]],
                    ["Gider", bilgi["expense"]],
                    ["Net Kâr", bilgi["profit"]]]
        self.sayfa_ekle(wb, "Özet", ["Bilgi", "Tutar"], satirlar, [2])

        satirlar = []
        for kanal, deger in bilgi["channels"].items():
            satirlar.append([kanal, deger[0], deger[1]])
        self.sayfa_ekle(wb, "Kanallar", ["Kanal", "Sipariş", "Ciro"], satirlar, [3], [2, 3])

        satirlar = []
        for ad, adet in bilgi["top"]:
            satirlar.append([ad, adet])
        self.sayfa_ekle(wb, "En Çok Satanlar", ["Ürün", "Adet"], satirlar)

    def siparis_raporu(self, wb, sayfa_adi, kaynak, baslangic, bitis):
        satirlar = []
        for s in self.db.orders_list(kaynak=kaynak, baslangic=baslangic, bitis=bitis, limit=0):
            if s["source"] == "Salon":
                yer = f"Masa {s['table']}"
            else:
                yer = s["delivery"]
            urunler = []
            for urun in s["items"]:
                urunler.append(f"{urun['qty']} x {urun['name']}")
            # iptal edilenler listede görünür ama toplama girmez
            toplam = s["total"]
            if s["status"] == "İptal":
                toplam = 0
            satirlar.append([s["no"], s["created_at"], s["source"], yer, s["customer"], s["phone"],
                             s["address"], ", ".join(urunler), s["products_total"], s["courier_fee"],
                             s["total"], s["status"], s["notes"], toplam])

        basliklar = ["No", "Tarih", "Kaynak", "Masa / Teslimat", "Müşteri", "Telefon", "Adres", "Ürünler",
                     "Ürün Tutarı", "Kurye Ücreti", "Toplam", "Durum", "Not", "İptal Hariç Toplam"]
        self.sayfa_ekle(wb, sayfa_adi, basliklar, satirlar, [9, 10, 11, 14], [14])

    def gider_raporu(self, wb, baslangic, bitis):
        satirlar = []
        for g in self.db.expenses_list(baslangic, bitis, 0):
            satirlar.append([g["created_at"], g["description"], g["kind"], g["amount"]])
        self.sayfa_ekle(wb, "Giderler", ["Tarih", "Açıklama", "Tür", "Tutar"], satirlar, [4], [4])

    def stok_raporu(self, wb):
        satirlar = []
        for s in self.db.stock_list():
            satirlar.append([s["name"], s["qty"], s["unit"], s["unit_price"], s["qty"] * s["unit_price"]])
        self.sayfa_ekle(wb, "Stok", ["Ürün", "Miktar", "Birim", "Birim Fiyat", "Değer"], satirlar, [4, 5], [5])

    def menu_raporu(self, wb):
        satirlar = []
        for urun in self.db.menu_list():
            satista = "Hayır"
            if urun["available"]:
                satista = "Evet"
            satirlar.append([urun["name"], urun["category"], urun["price"], satista])
        self.sayfa_ekle(wb, "Menü", ["Ürün", "Kategori", "Fiyat", "Satışta"], satirlar, [3])

    def masa_raporu(self, wb):
        satirlar = []
        for masa in self.db.tables_list():
            satirlar.append([masa["number"], masa["seats"], masa["status"]])
        self.sayfa_ekle(wb, "Masalar", ["Masa", "Kişilik", "Durum"], satirlar)

    def sayfa_ekle(self, wb, sayfa_adi, basliklar, satirlar, para=[], toplanacak=[]):
        # para: ₺ olan sütunlar, toplanacak: altına toplam yazılacak sütunlar
        ws = wb.create_sheet(sayfa_adi)
        ws.append(basliklar)
        for satir in satirlar:
            ws.append(satir)

        for sutun in range(1, len(basliklar) + 1):
            harf = get_column_letter(sutun)
            genislik = 12
            for hucre in ws[harf]:
                hucre.alignment = Alignment(vertical="top", wrap_text=True)
                # "=" ile başlayan yazı formül sayılmasın
                if str(hucre.value).startswith("="):
                    hucre.data_type = "s"

                if hucre.row == 1:
                    hucre.font = Font(bold=True, color="FFFFFF")
                    hucre.fill = PatternFill("solid", fgColor="D4572B")
                elif sutun in para:
                    hucre.number_format = '#,##0.00 "₺"'
                elif isinstance(hucre.value, datetime):
                    hucre.number_format = "dd.mm.yyyy hh:mm"
                    genislik = 18
                genislik = max(genislik, len(str(hucre.value or "")) + 3)
            ws.column_dimensions[harf].width = min(genislik, 50)

        son = ws.max_row
        ws.freeze_panes = "A2"
        ws.auto_filter.ref = f"A1:{get_column_letter(len(basliklar))}{son}"

        if toplanacak and satirlar:
            ws.cell(son + 1, 1, "TOPLAM").font = Font(bold=True)
            for sutun in toplanacak:
                harf = get_column_letter(sutun)
                hucre = ws.cell(son + 1, sutun, f"=SUM({harf}2:{harf}{son})")
                hucre.font = Font(bold=True)
                if sutun in para:
                    hucre.number_format = '#,##0.00 "₺"'
