# ==========================================
# PROJE ADI: BIST Hibrit Akıllı Ajan
# DOSYA: main.py (Akıllı Doğal Sohbet Yöneticisi)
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

class BistAkilliSohbetAsistani:
    def __init__(self):
        print("🤖 BIST Akıllı Sohbet Asistanı Başlatılıyor...")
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

                # 1. ZAMAN / SÜRE SORULARI
                if "ne zaman" in metin or "süre" in metin or "kaç dk" in metin:
                    self.bot.mesaj_gonder("Üstadım sistemimiz bulutta anlık çalışır; tarama komutu verdiğinizde yfinance verilerini çekip XGBoost ile işleyerek saniyeler içinde raporu önünüze getiririm.")

                # 2. SELAMLAMA VE HAL-HATIR
                elif any(k in metin for k in ["merhaba", "selam", "oradasın", "ordamisin", "nasılsın"]):
                    self.bot.mesaj_gonder("Aleykümselam üstadım! Buradayım, tüm dikkatimle seni dinliyorum. Portföyümüzü konuşabilir ya da dilediğin hisseyi sorabilirsin.")

                # 3. HİSSE EKLEME / ALIM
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
                        self.bot.mesaj_gonder(f"Not ettim üstadım! 🤝 `{hisse}` hissesinden `{lot} lot`u `{fiyat} ₺` maliyetle portföy hafızasına kaydettim.")
                    else:
                        self.bot.mesaj_gonder("Not ettim üstadım ancak formatı tam çıkaramadım. Örnek: 'THYAO 310 lot 50 liradan aldım' yazabilirsin.")

                # 4. ÖZEL HİSSE ANALİZİ (Örn: "DMRGD analiz et" veya "THYAO nasıl")
                elif any(hisse_adi in metin for hisse_adi in ["dmrgd", "thyao", "GARAN".lower(), "ASELS".lower(), "EREGL".lower()]):
                    # Hangi hissenin sorulduğunu bul
                    aranan_hisse = "DMRGD"
                    for h in ["dmrgd", "thyao", "garan", "asels", "eregl"]:
                        if h in metin:
                            aranan_hisse = h.upper()
                    
                    self.bot.mesaj_gonder(f"🔍 `{aranan_hisse}` için anlık verileri çekiyor ve XGBoost modelini çalıştırıyorum...")
                    df = self.veri_motoru.hisse_verisi_cek(aranan_hisse, periyot="6mo")
                    if not df.empty:
                        df_teknik = self.teknik_motor.gostergeleri_hesapla(df)
                        tahmin = self.xgboost_motor.model_egit_ve_tahmin_et(df_teknik)
                        son_fiyat = float(df_teknik['Close'].iloc[-1])
                        
                        # Portföyde var mı kontrol et
                        maliyet = 0
                        lot = 0
                        for p in self.hafiza.get("portfoy", []):
                            if p["hisse"] == aranan_hisse:
                                maliyet = p['maliyet']
                                lot = p['lot']
                                break

                        if maliyet > 0:
                            getiri_yuzde = ((son_fiyat - maliyet) / maliyet) * 100
                            bilgi = f"• Maliyetin: {maliyet} ₺ | Lot: {lot} | Getiri: %{getiri_yuzde:.2f}\n"
                        else:
                            bilgi = f"• Portföyünde kayıtlı değil (Gözlem aşamasında).\n"

                        rapor = (f"📈 **{aranan_hisse} Detaylı Analizim:**\n"
                                 f"{bilgi}"
                                 f"• Güncel Fiyat: {son_fiyat:.2f} ₺\n"
                                 f"• XGBoost Sinyal: **{tahmin['sinyal']}** (Olasılık: %{tahmin['olasilik']})\n"
                                 f"💡 *Yorumum:* Teknik veriler ışığında modelimiz bu yönde sinyal üretiyor üstadım.")
                        self.bot.mesaj_gonder(rapor)

                # 5. GENEL PORTFÖY TARAMASI (Sadece net olarak portföy veya genel tarama istenirse)
                elif metin == "tarama yap" or metin == "portföy" or metin == "portfoy" or metin == "durum":
                    portfoy_listesi = self.hafiza.get("portfoy", [])
                    if not portfoy_listesi:
                        self.bot.mesaj_gonder("Hafızamda aktif kayıtlı bir portföy görünmüyor üstadım.")
                    else:
                        self.bot.mesaj_gonder("📊 Tüm portföyü tarıyorum...")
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

                                rapor = (f"📈 **{hisse} Durum Raporu:**\n"
                                         f"• Maliyet: {maliyet} ₺ | Lot: {lot}\n"
                                         f"• Güncel Fiyat: {son_fiyat:.2f} ₺ (Getiri: %{getiri_yuzde:.2f})\n"
                                         f"• XGBoost Sinyal: **{tahmin['sinyal']}** (Olasılık: %{tahmin['olasilik']})")
                                self.bot.mesaj_gonder(rapor)
                else:
                    self.bot.mesaj_gonder(f"Mesajını aldım üstadım: '{orijinal_metin}'. Sizinle sohbet ediyorum, portföy durumunu görmek için 'portföy' yazabilir ya da dilediğiniz hisseyi sorabilirsiniz.")

        except Exception as e:
            print(f"Hata: {e}")

if __name__ == "__main__":
    asistan = BistAkilliSohbetAsistani()
    for _ in range(12):
        asistan.mesajlari_isle()
        time.sleep(5)
