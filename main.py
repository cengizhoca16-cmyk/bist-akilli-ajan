# ==========================================
# PROJE ADI: BIST Hibrit Akıllı Ajan
# DOSYA: main.py (Kesin Sonuç Döndüren Kararlı Sürüm)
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

class BistGarantiAsistan:
    def __init__(self):
        print("🤖 BIST Garanti Asistan Başlatılıyor...")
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

                # 1. SELAMLAMA VEYA SÜRE SORULARI
                if "ne zaman" in metin or "süre" in metin:
                    self.bot.mesaj_gonder("Üstadım sistem anlık çalışır, veriler çekildiği anda rapor saniyeler içinde gelir.")
                elif any(k in metin for k in ["merhaba", "selam", "nasılsın", "oradasın"]):
                    self.bot.mesaj_gonder("Aleykümselam üstadım! Buradayım. Hisseni analiz etmek için hazır.")

                # 2. HİSSE ANALİZİ (DMRGD, THYAO vb.)
                elif any(h in metin for h in ["dmrgd", "thyao", "araniz", "analiz", "tara", "portföy"]):
                    aranan_hisse = "DMRGD"
                    for h in ["dmrgd", "thyao", "garan", "asels", "eregl"]:
                        if h in metin:
                            aranan_hisse = h.upper()

                    self.bot.mesaj_gonder(f"🔍 `{aranan_hisse}` verileri işleniyor, lütfen bekleyin...")
                    
                    try:
                        df = self.veri_motoru.hisse_verisi_cek(aranan_hisse, periyot="6mo")
                        if df is not None and not df.empty:
                            df_teknik = self.teknik_motor.gostergeleri_hesapla(df)
                            tahmin = self.xgboost_motor.model_egit_ve_tahmin_et(df_teknik)
                            son_fiyat = float(df_teknik['Close'].iloc[-1])
                            
                            maliyet, lot = 0, 0
                            for p in self.hafiza.get("portfoy", []):
                                if p["hisse"] == aranan_hisse:
                                    maliyet = p['maliyet']
                                    lot = p['lot']
                                    break

                            bilgi = f"• Maliyet: {maliyet} ₺ | Lot: {lot}\n" if maliyet > 0 else "• Portföyde kayıtlı değil (Gözlemde)\n"
                            
                            rapor = (f"📈 **{aranan_hisse} Analiz Sonucu:**\n"
                                     f"{bilgi}"
                                     f"• Güncel Fiyat: {son_fiyat:.2f} ₺\n"
                                     f"• XGBoost Sinyal: **{tahmin['sinyal']}** (Olasılık: %{tahmin['olasilik']})\n"
                                     f"💡 *Değerlendirme:* Model verileri işledi, görünüm aktif olarak takip ediliyor üstadım.")
                            self.bot.mesaj_gonder(rapor)
                        else:
                            self.bot.mesaj_gonder(f"⚠️ `{aranan_hisse}` için veri çekilemedi, lütfen hisse kodunu kontrol edin üstadım.")
                    except Exception as err:
                        self.bot.mesaj_gonder(f"⚠️ Analiz sırasında teknik bir hata oluştu: {str(err)}")
                else:
                    self.bot.mesaj_gonder(f"Mesajını aldım üstadım: '{orijinal_metin}'. Analiz için 'DMRGD analiz et' yazabilirsin.")

        except Exception as e:
            print(f"Hata: {e}")

if __name__ == "__main__":
    asistan = BistGarantiAsistan()
    for _ in range(12):
        asistan.mesajlari_isle()
        time.sleep(5)
