# ==========================================
# PROJE ADI: BIST Hibrit Akıllı Ajan
# DOSYA: main.py (Gerçek Çoklu Portföy Tarama Sürümü)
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

class BistGenelTaramaAsistani:
    def __init__(self):
        print("🤖 BIST Genel Tarama Asistanı Başlatılıyor...")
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
            "portfoy": [
                {"hisse": "DMRGD", "maliyet": 7.09, "lot": 375, "tarih": "2026-12-01"}
            ],
            "gecmis_islemler": [],
            "notlar": ["Portföy takip ediliyor."]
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

                # 1. SELAMLAMA VEYA SÜRE
                if any(k in metin for k in ["merhaba", "selam", "nasılsın", "oradasın"]):
                    self.bot.mesaj_gonder("Aleykümselam üstadım! Portföyünü eksiksiz taramak için hazır durumdayım.")

                # 2. GENEL TARAMA / PORTFÖYÜN TAMAMINI LİSTELEME
                elif "tarama" in metin or "portföy" in metin or "portfoy" in metin or "tara" in metin or "durum" in metin:
                    portfoy_listesi = self.hafiza.get("portfoy", [])
                    if not portfoy_listesi:
                        self.bot.mesaj_gonder("Hafızamda kayıtlı aktif portföy bulunmuyor üstadım.")
                    else:
                        self.bot.mesaj_gonder(f"🔍 Portföydeki toplam {len(portfoy_listesi)} hisse için genel tarama başlatıldı...")
                        
                        for p in portfoy_listesi:
                            hisse = p["hisse"]
                            maliyet = p['maliyet']
                            lot = p['lot']
                            
                            try:
                                df = self.veri_motoru.hisse_verisi_cek(hisse, periyot="3mo")
                                if df is not None and not df.empty:
                                    son_fiyat = float(df['Close'].iloc[-1])
                                    getiri_yuzde = ((son_fiyat - maliyet) / maliyet) * 100 if maliyet > 0 else 0
                                    
                                    sinyal = "BEKLE"
                                    olasilik = 50.0
                                    try:
                                        df_teknik = self.teknik_motor.gostergeleri_hesapla(df)
                                        tahmin = self.xgboost_motor.model_egit_ve_tahmin_et(df_teknik)
                                        sinyal = tahmin.get('sinyal', 'BEKLE')
                                        olasilik = tahmin.get('olasilik', 50.0)
                                    except:
                                        pass

                                    rapor = (f"📊 **{hisse} Genel Tarama Raporu:**\n"
                                             f"• Maliyet: {maliyet} ₺ | Lot: {lot}\n"
                                             f"• Güncel Fiyat: {son_fiyat:.2f} ₺\n"
                                             f"• Getiri: %{getiri_yuzde:.2f}\n"
                                             f"• XGBoost Sinyal: **{sinyal}** (Olasılık: %{olasilik})")
                                    self.bot.mesaj_gonder(rapor)
                                    time.sleep(1) # Mesaj çakışmasını önlemek için minik bekleme
                            except Exception as e:
                                self.bot.mesaj_gonder(f"⚠️ {hisse} taranırken hata oluştu: {str(e)}")
                else:
                    self.bot.mesaj_gonder(f"Mesajını aldım üstadım: '{orijinal_metin}'. Tüm portföyü taramak için 'genel tarama yap' yazabilirsin.")

        except Exception as e:
            print(f"Hata: {e}")

if __name__ == "__main__":
    asistan = BistGenelTaramaAsistani()
    for _ in range(12):
        asistan.mesajlari_isle()
        time.sleep(5)
