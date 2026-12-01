# ==========================================
# PROJE ADI: BIST Hibrit Akıllı Ajan
# DOSYA: main.py (Master Controller)
# ==========================================

import os
from datetime import datetime
from src.veri_cekici import VeriCekici
from src.teknik_ajan import TeknikAnalizAjani
from src.xgboost_motor import XGBoostTahminMotoru
from src.telegram_bot import TelegramBot

class BistHibritAjanMaster:
    def __init__(self):
        print("🤖 BIST Hibrit Akıllı Ajan (XGBoost Aktif) Başlatılıyor...")
        self.portfoy = []  # Örn: [{"hisse": "THYAO", "maliyet": 310.0, "lot": 50}]
        self.veri_motoru = VeriCekici()
        self.teknik_motor = TeknikAnalizAjani()
        self.xgboost_motor = XGBoostTahminMotoru()
        
        # GitHub Secrets üzerinden Telegram token ve chat ID alımı
        TOKEN = os.getenv("TELEGRAM_TOKEN", "TOKEN_YOK")
        CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "CHAT_ID_YOK")
        self.bot = TelegramBot(TOKEN, CHAT_ID)

    def portfoye_ekle(self, hisse: str, fiyat: float, lot: int):
        hisse_kodu = hisse.upper()
        self.portfoy.append({
            "hisse": hisse_kodu,
            "maliyet": fiyat,
            "lot": lot,
            "tarih": datetime.now().strftime("%Y-%m-%d %H:%M")
        })
        mesaj = f"✅ Portföye Eklendi: **{hisse_kodu}** | Maliyet: {fiyat} ₺ | Adet: {lot} Lot. Saatlik takip başlatıldı."
        print(mesaj)
        self.bot.mesaj_gonder(mesaj)
        return mesaj

    def portfoyden_cikar(self, hisse: str, satis_fiyati: float):
        hisse_kodu = hisse.upper()
        for item in self.portfoy:
            if item["hisse"] == hisse_kodu:
                maliyet = item["maliyet"]
                adet = item["lot"]
                kar_zarar_tl = (satis_fiyati - maliyet) * adet
                kar_zarar_yuzde = ((satis_fiyati - maliyet) / maliyet) * 100
                self.portfoy.remove(item)
                mesaj = f"💰 Satış Gerçekleşti: {hisse_kodu}\nKâr/Zarar: %{kar_zarar_yuzde:.2f} ({kar_zarar_tl:+.2f} ₺)."
                print(mesaj)
                self.bot.mesaj_gonder(mesaj)
                return mesaj
        return f"⚠️ {hisse_kodu} portföyünüzde bulunamadı."

    def seans_ici_saatlik_kontrol(self):
        """Borsa açıkken portföyü tarar ve XGBoost + Teknik sinyalleri kontrol eder."""
        simdi = datetime.now().strftime("%H:%M")
        print(f"[{simdi}] Seans İçi XGBoost Kontrolü Yapılıyor...")
        
        if not self.portfoy:
            self.bot.mesaj_gonder("ℹ️ Portföyünüzde henüz takip edilen hisse bulunmuyor.")
            return

        for p in self.portfoy:
            hisse = p["hisse"]
            df = self.veri_motoru.hisse_verisi_cek(hisse, periyot="6mo")
            if not df.empty:
                df_teknik = self.teknik_motor.gostergeleri_hesapla(df)
                tahmin = self.xgboost_motor.model_egit_ve_tahmin_et(df_teknik)
                
                son_fiyat = float(df_teknik['Close'].iloc[-1])
                mesaj = (f"🔍 **Canlı Portföy Raporu: {hisse}**\n"
                         f"Fiyat: {son_fiyat:.2f} ₺\n"
                         f"XGBoost Sinyal: **{tahmin['sinyal']}** (Yükseliş İhtimali: %{tahmin['olasilik']})")
                self.bot.mesaj_gonder(mesaj)

    def gunluk_rapor_olustur(self):
        rapor = "📊 **BIST Günlük XGBoost & Teknik Ajan Raporu**\nSistem tüm modellerle aktif ve çalışır durumda."
        self.bot.mesaj_gonder(rapor)

if __name__ == "__main__":
    ajan = BistHibritAjanMaster()
    # Test aşamasında Telegram bağlantısını doğrulamak için günlük rapor tetiklenir:
    ajan.gunluk_rapor_olustur()
