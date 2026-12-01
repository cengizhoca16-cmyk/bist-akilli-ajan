# ==========================================
# PROJE ADI: BIST Hibrit Akıllı Ajan
# DOSYA: main.py (Kesin Ayrıştırılmış Doğal Sohbet Modu)
# ==========================================

import os
import json
import time
import requests
from datetime import datetime
from src.veri_cekici import VeriCekici
from src.teknik_ajan import TeknikAnalizAjani
from src.xgboost_motor import XGBoostTahminMotoru
from src.telegram_bot import TelegramBot

HAFIZA_DOSYASI = "hafiza.json"

class BistNetAsistan:
    def __init__(self):
        print("🤖 BIST Net Asistan Başlatılıyor...")
        self.hafiza = self.hafiza_yukle()
        self.veri_motoru = VeriCekici()
        self.teknik_motor = TeknikAnalizAjani()
        self.xgboost_motor = XGBoostTahminMotoru()
        
        self.TOKEN = os.getenv("TELEGRAM_TOKEN", "TOKEN_YOK")
        self.CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "CHAT_ID_YOK")
        self.bot = TelegramBot(self.TOKEN, self.CHAT_ID)
        self.son_mesaj_id = 0

    def hafiza_yukle(self):
        if os.path.exists(HAFIZA_DOSYASI):
            try:
                with open(HAFIZA_DOSYASI, "r", encoding="utf-8") as f:
                    return json.load(f)
            except:
                pass
        return {
            "portfoy": [{"hisse": "DMRGD", "maliyet": 7.09, "lot": 375, "tarih": "2026-12-01"}],
            "gecmis_islemler": [],
            "notlar": ["DMRGD stratejik olarak takip ediliyor."]
        }

    def hafiza_kaydet(self):
        try:
            with open(HAFIZA_DOSYASI, "w", encoding="utf-8") as f:
                json.dump(self.hafiza, f, ensure_ascii=False, indent=4)
        except Exception as e:
            print(f"Hafıza kayıt hatası: {e}")

    def mesajlari_isle(self):
        url = f"https://api.telegram.org/bot{self.TOKEN}/getUpdates?offset={self.son_mesaj_id + 1}&timeout=30"
        try:
            response = requests.get(url, timeout=35)
            veri = response.json()
            if not veri.get("ok"):
                return

            for sonuc in veri.get("result", []):
                self.son_mesaj_id = sonuc["update_id"]
                mesaj_objesi = sonuc.get("message", {})
                orijinal_metin = mesaj_objesi.get("text", "").strip()
                metin = orijinal_metin.lower()
                gonderen_id = str(mesaj_objesi.get("from", {}).get("id", ""))

                if self.CHAT_ID != "CHAT_ID_YOK" and gonderen_id != str(self.CHAT_ID):
                    continue

                if not metin:
                    continue

                print(f"Alınan Mesaj: {orijinal_metin}")

                # 1. SELAMLAMA / HAL-HATIR VE GENEL SORULAR (Öncelikli)
                if any(k in metin for k in ["merhaba", "selam", "oradasın", "ordamisin", "nasılsın", "ne zaman"]):
                    if "ne zaman" in metin:
                        self.bot.mesaj_gonder("Üstadım sistemimiz anlık olarak çalışır; tarama komutu verdiğinizde saniyeler içinde sonuçları getiririm.")
                    else:
                        self.bot.mesaj_gonder("Aleykümselam üstadım! Buradayım. Portföy durumunu görmek için 'tarama yap' diyebilir veya hisse sorabilirsiniz.")

                # 2. HİSSE EKLEME VEYA ALIM
                elif "aldım" in metin or "aldim" in metin or "ekle" in metin or "maliyet" in metin:
                    parcalar = orijinal_metin.replace(",", ".").split()
                    sayilar = []
                    kelimeler = []
                    for p in parcalar:
                        temiz_p = p.replace('₺', '').replace('lot', '').strip()
                        if temiz_p.replace('.', '', 1).isdigit():
                            sayilar.append(float(temiz_p))
                        elif len(temiz_p) > 1 and not any(c in temiz_p.lower() for c in ["aldım", "aldim", "ekle", "lot", "maliyet"]):
                            kelimeler.append(temiz_p.upper())

                    if len(sayilar) >= 2 and kelimeler:
                        hisse = kelimeler[0]
                        fiyat = sayilar[0] if sayilar[0] < 100 else sayilar[1]
                        lot = int(sayilar[1] if sayilar[0] < 100 else sayilar[0])
                        
                        self.hafiza["portfoy"].append({"hisse": hisse, "maliyet": fiyat, "lot": lot})
                        self.hafiza_kaydet()
                        self.bot.mesaj_gonder(f"Harika üstadım! 🤝 `{hisse}` hissesinden `{lot} lot`u `{fiyat} ₺` maliyetle hafızaya ekledim.")
                    else:
                        self.bot.mesaj_gonder("Not ettim ancak formatı tam çözemedim. Örnek: 'THYAO 310 lot 50 liradan aldım' yazabilirsin.")

                # 3. TARAMA VE ANALİZ (Yalnızca net olarak tarama veya analiz istendiğinde)
                elif "tarama" in metin or "tara" in metin or "portföy" in metin or "portfoy" in metin or "durum" in metin or "analiz" in metin:
                    portfoy_listesi = self.hafiza.get("portfoy", [])
                    if not portfoy_listesi:
                        self.bot.mesaj_gonder("Hafızamda aktif kayıtlı bir portföy görünmüyor üstadım.")
                    else:
                        self.bot.mesaj_gonder("🔍 Tarama başlatıldı! Portföydeki hisseler inceleniyor, XGBoost sinyalleri hesaplanıyor...")
                        for p in portfoy_listesi:
                            hisse = p["hisse"]
                            df = self.veri_motoru.hisse_verisi_cek(hisse, periyot="6mo")
                            if not df.empty:
                                df_teknik = self.teknik_motor.gostergeleri_hesapla(df)
                                tahmin = self.xgboost_motor.model_egit_ve_tahmin_et(df_teknik)
                                son_fiyat = float(df_teknik['Close'].iloc[-1])
                                maliyet = p['maliyet']
                                lot = p['lot']
                                getiri_yuzde = ((son_fiyat - maliyet) / maliyet) * 100

                                if tahmin['sinyal'] == "AL":
                                    yorum = "Teknik görünüm ve XGBoost olasılığı güçlü, yön yukarı."
                                elif tahmin['sinyal'] == "SAT":
                                    yorum = "Piyasada yorulma sinyali var, dikkatli olunmalı."
                                else:
                                    yorum = "Yatay seyir izliyor, takipteyiz."

                                rapor = (f"📈 **{hisse} Analiz Raporu:**\n"
                                         f"• Maliyet: {maliyet} ₺ | Lot: {lot}\n"
                                         f"• Güncel Fiyat: {son_fiyat:.2f} ₺ (Getiri: %{getiri_yuzde:.2f})\n"
                                         f"• XGBoost Sinyal: **{tahmin['sinyal']}** (Olasılık: %{tahmin['olasilik']})\n"
                                         f"💡 *Yorumum:* {yorum}")
                                self.bot.mesaj_gonder(rapor)
                else:
                    self.bot.mesaj_gonder(f"Mesajını aldım üstadım: '{orijinal_metin}'. Portföy analizi için 'tarama yap' yazabilirsin.")

        except Exception as e:
            print(f"Hata: {e}")

if __name__ == "__main__":
    asistan = BistNetAsistan()
    for _ in range(12):
        asistan.mesajlari_isle()
        time.sleep(5)
