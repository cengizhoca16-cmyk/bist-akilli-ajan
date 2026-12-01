# ==========================================
# PROJE ADI: BIST Hibrit Akıllı Ajan
# DOSYA: main.py (Genişletilmiş Sohbet ve Durum Yönetimi)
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

class BistEsnekAjan:
    def __init__(self):
        print("🤖 BIST Esnek Ajan Başlatılıyor...")
        self.hafiza = self.hafiza_yukle()
        self.veri_motoru = VeriCekici()
        self.teknik_motor = TeknikAnalizAjani()
        self.xgboost_motor = XGBoostTahminMotoru()
        
        self.TOKEN = os.getenv("TELEGRAM_TOKEN", "TOKEN_YOK")
        self.CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "CHAT_ID_YOK")
        self.bot = TelegramBot(self.TOKEN, self.CHAT_ID)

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

    def calis(self):
        url = f"https://api.telegram.org/bot{self.TOKEN}/getUpdates?limit=5"
        try:
            response = requests.get(url, timeout=20)
            veri = response.json()
            if not veri.get("ok"):
                print("Telegram bağlantı hatası!")
                return

            sonuclar = veri.get("result", [])
            if not sonuclar:
                print("Yeni mesaj bulunamadı.")
                return

            en_son = sonuclar[-1]
            mesaj_objesi = en_son.get("message", {})
            orijinal_metin = mesaj_objesi.get("text", "").strip()
            metin = orijinal_metin.lower()
            gonderen_id = str(mesaj_objesi.get("from", {}).get("id", ""))

            if self.CHAT_ID != "CHAT_ID_YOK" and gonderen_id != str(self.CHAT_ID):
                return

            print(f"İşlenen Mesaj: {orijinal_metin}")

            # 1. AYARLAR VE DURUM SORULARI
            if "ayar" in metin or "ayarlar" in metin or "durumun" in metin:
                aktif_hisseler = ", ".join([p["hisse"] for p in self.hafiza["portfoy"]])
                cevap = (f"⚙️ **Ajan Sistem Durumu & Ayarları:**\n"
                         f"• Aktif Takip Edilen Hisseler: {aktif_hisseler}\n"
                         f"• Yapay Zeka Motoru: XGBoost (Aktif)\n"
                         f"• Teknik Göstergeler: RSI, MACD, EMA (Aktif)\n"
                         f"• Hafıza Dosyası: {HAFIZA_DOSYASI} (Senkronize)")
                self.bot.mesaj_gonder(cevap)

            # 2. PORTFÖY VE ANALİZ SORULARI
            elif "portföy" in metin or "portfoy" in metin or "durum" in metin or "analiz" in metin:
                if not self.hafiza["portfoy"]:
                    self.bot.mesaj_gonder("Hafızamda aktif portföy bulunmuyor üstadım.")
                else:
                    self.bot.mesaj_gonder("📊 Portföy taranıyor, XGBoost sinyalleri hazırlanıyor...")
                    for p in self.hafiza["portfoy"]:
                        hisse = p["hisse"]
                        df = self.veri_motoru.hisse_verisi_cek(hisse, periyot="6mo")
                        if not df.empty:
                            df_teknik = self.teknik_motor.gostergeleri_hesapla(df)
                            tahmin = self.xgboost_motor.model_egit_ve_tahmin_et(df_teknik)
                            son_fiyat = float(df_teknik['Close'].iloc[-1])
                            maliyet = p['maliyet']
                            lot = p['lot']
                            getiri_yuzde = ((son_fiyat - maliyet) / maliyet) * 100

                            rapor = (f"📈 **{hisse} Durum Raporu:**\n"
                                     f"• Maliyet: {maliyet} ₺ | Lot: {lot}\n"
                                     f"• Güncel Fiyat: {son_fiyat:.2f} ₺ (Getiri: %{getiri_yuzde:.2f})\n"
                                     f"• XGBoost Sinyal: **{tahmin['sinyal']}** (Olasılık: %{tahmin['olasilik']})")
                            self.bot.mesaj_gonder(rapor)
            else:
                self.bot.mesaj_gonder(f"Mesajını aldım üstadım: '{orijinal_metin}'. Portföy durumunu görmek için 'portföy' veya sistem durumunu görmek için 'ayarlar' yazabilirsin.")

        except Exception as e:
            print(f"Çalışma Hatası: {e}")

if __name__ == "__main__":
    ajan = BistEsnekAjan()
    ajan.calis()
