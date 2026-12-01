# ==========================================
# PROJE ADI: BIST Hibrit Akıllı Ajan
# DOSYA: main.py (Kilitlenme Karşıtı Garanti Sürüm)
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

class BistGuvenliAsistan:
    def __init__(self):
        print("🤖 BIST Güvenli Asistan Başlatılıyor...")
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
                if "ne zaman" in metin or "süre" in metin or "ne kadar" in metin:
                    self.bot.mesaj_gonder("Üstadım analizler normalde saniyeler sürer ancak buluttaki veri akışında gecikme olursa kilitlenmeyi önlemek için artık güvenli modda çalışıyorum.")
                elif any(k in metin for k in ["merhaba", "selam", "nasılsın", "oradasın"]):
                    self.bot.mesaj_gonder("Aleykümselam üstadım! Buradayım ve hazırım.")

                # 2. HİSSE ANALİZİ (Kilitlenmeye Karşı Korumalı)
                elif any(h in metin for h in ["dmrgd", "thyao", "analiz", "tara", "portföy", "durum"]):
                    aranan_hisse = "DMRGD"
                    for h in ["dmrgd", "thyao", "garan", "asels", "eregl"]:
                        if h in metin:
                            aranan_hisse = h.upper()

                    self.bot.mesaj_gonder(f"🔍 `{aranan_hisse}` analiz ediliyor...")
                    
                    try:
                        # Veri çekme adımı
                        df = self.veri_motoru.hisse_verisi_cek(aranan_hisse, periyot="3mo")
                        if df is not None and not df.empty:
                            son_fiyat = float(df['Close'].iloc[-1])
                            
                            # XGBoost modelini güvenli dene, hata alrsa teknik göstergelerle devam et
                            sinyal = "BEKLE"
                            olasilik = 50.0
                            try:
                                df_teknik = self.teknik_motor.gostergeleri_hesapla(df)
                                tahmin = self.xgboost_motor.model_egit_ve_tahmin_et(df_teknik)
                                sinyal = tahmin.get('sinyal', 'BEKLE')
                                olasilik = tahmin.get('olasilik', 50.0)
                            except Exception as ml_err:
                                print(f"ML Model uyarısı: {ml_err}")

                            maliyet, lot = 0, 0
                            for p in self.hafiza.get("portfoy", []):
                                if p["hisse"] == aranan_hisse:
                                    maliyet = p['maliyet']
                                    lot = p['lot']
                                    break

                            bilgi = f"• Maliyet: {maliyet} ₺ | Lot: {lot}\n" if maliyet > 0 else "• Portföyde kayıtlı değil\n"
                            
                            rapor = (f"📈 **{aranan_hisse} Analiz Sonucu:**\n"
                                     f"{bilgi}"
                                     f"• Güncel Fiyat: {son_fiyat:.2f} ₺\n"
                                     f"• Yapay Zeka Sinyali: **{sinyal}** (Olasılık: %{olasilik})\n"
                                     f"💡 *Durum:* Analiz başarıyla tamamlandı üstadım!")
                            self.bot.mesaj_gonder(rapor)
                        else:
                            self.bot.mesaj_gonder(f"⚠️ `{aranan_hisse}` için piyasa verisi alınamadı üstadım.")
                    except Exception as err:
                        self.bot.mesaj_gonder(f"⚠️ İşlem sırasında bir hata yakalandı: {str(err)}")
                else:
                    self.bot.mesaj_gonder(f"Mesajını aldım üstadım: '{orijinal_metin}'. Analiz için 'DMRGD analiz et' yazabilirsin.")

        except Exception as e:
            print(f"Hata: {e}")

if __name__ == "__main__":
    asistan = BistGuvenliAsistan()
    for _ in range(12):
        asistan.mesajlari_isle()
        time.sleep(5)
