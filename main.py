# ==========================================
# PROJE ADI: BIST Muhakeme ve Hafıza Asistanı
# DOSYA: main.py (Kararlı Hafıza ve Sohbet Modu)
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

class BistMuhakemeAsistani:
    def __init__(self):
        print("🤖 BIST Muhakeme Asistanı Başlatılıyor...")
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

    def son_mesajlari_kontrol_et_ve_cevapla(self):
        url = f"https://api.telegram.org/bot{self.TOKEN}/getUpdates?limit=5&allowed_updates=[\"message\"]"
        try:
            response = requests.get(url, timeout=20)
            veri = response.json()
            if not veri.get("ok"):
                return

             sonuclar = veri.get("result", [])
            if not sonuclar:
                return

            # En son gelen mesajı al
            en_son = sonuclar[-1]
            mesaj_objesi = en_son.get("message", {})
            orijinal_metin = mesaj_objesi.get("text", "").strip()
            metin = orijinal_metin.lower()
            gonderen_id = str(mesaj_objesi.get("from", {}).get("id", ""))
            mesaj_id = mesaj_objesi.get("message_id")

            if self.CHAT_ID != "CHAT_ID_YOK" and gonderen_id != str(self.CHAT_ID):
                return

            # Daha önce işlenmiş mesajları tekrar işleme engeli için bir kontrol ekleyebiliriz
            # Şimdilik basitçe portföy durumunu veya ekleme talebini işleyelim:

            print(f"İşlenen Mesaj: {orijinal_metin}")

            if "ekle" in metin or "aldım" in metin or "aldim" in metin or metin.startswith("/ekle"):
                parcalar = orijinal_metin.replace(",", ".").replace("/ekle", "").split()
                sayilar = []
                kelimeler = []
                for p in parcalar:
                    temiz_p = p.replace('₺', '').replace('lot', '').strip()
                    if temiz_p.replace('.', '', 1).isdigit():
                        sayilar.append(float(temiz_p))
                    elif len(temiz_p) > 1:
                        kelimeler.append(temiz_p.upper())

                if len(sayilar) >= 2 and kelimeler:
                    hisse = kelimeler[0]
                    fiyat = sayilar[0] if sayilar[0] < 100 else sayilar[1]
                    lot = int(sayilar[1] if sayilar[0] < 100 else sayilar[0])
                    
                    self.hafiza["portfoy"].append({"hisse": hisse, "maliyet": fiyat, "lot": lot})
                    self.hafiza["gecmis_islemler"].append(f"{hisse}: {lot} lot, {fiyat} ₺ maliyetle alındı.")
                    self.hafiza_kaydet()
                    
                    cevap = f"Not ettim üstadım! 🧠✍️ `{hisse}` hissesinden `{lot} lot`u `{fiyat} ₺` maliyetle portföy hafızama işledim."
                else:
                    cevap = "Üstadım ekleme yapmak için: `THYAO 310 lot 50` gibi yazabilirsin."
                self.bot.mesaj_gonder(cevap)

            elif "portföy" in metin or "portfoy" in metin or "durum" in metin or "analiz" in metin or "yorum" in metin:
                if not self.hafiza["portfoy"]:
                    self.bot.mesaj_gonder("Hafızamda şu an aktif kayıtlı bir portföy görünmüyor üstadım.")
                else:
                    self.bot.mesaj_gonder("🧠 Hafızamı yüklüyorum, piyasa verilerini ve yapay zeka sinyallerini tarıyorum...")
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
                            
                            muhakeme = "Güçlü duruyor, trend pozitif." if tahmin['sinyal'] == "AL" else "Temkinli olmakta fayda var."

                            rapor = (f"📊 **{hisse} Durum Raporu:**\n"
                                     f"• Maliyet: {maliyet} ₺ | Lot: {lot}\n"
                                     f"• Güncel Fiyat: {son_fiyat:.2f} ₺ (Getiri: %{getiri_yuzde:.2f})\n"
                                     f"• XGBoost Sinyal: **{tahmin['sinyal']}** (Olasılık: %{tahmin['olasilik']})\n"
                                     f"💡 *Yorumum:* {muhakeme}")
                            self.bot.mesaj_gonder(rapor)

            elif "merhaba" in metin or "selam" in metin:
                self.bot.mesaj_gonder("Aleykümselam üstadım! Buradayım, hafızam ve XGBoost modellerimle tam kadro göreve hazırım.")

        except Exception as e:
            print(f"Hata: {e}")

if __name__ == "__main__":
    asistan = BistMuhakemeAsistani()
    # Çalıştığı anda Telegram'dan son mesajı kontrol edip yanıtlar
    asistan. son_mesajlari_kontrol_et_ve_cevapla()
