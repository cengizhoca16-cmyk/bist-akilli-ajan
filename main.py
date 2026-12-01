# ==========================================
# PROJE ADI: BIST Hibrit Akıllı Ajan
# DOSYA: main.py (Kapsamlı BIST Piyasa Tarama ve Sohbet Modu)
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

# BIST piyasasının en likit ve popüler tarama havuzu (Genişletilebilir)
BIST_TARAMA_LISTESI = [
    "THYAO", "GARAN", "AKBNK", "ISCTR", "EREGL", "KCHOL", "TUPRS", "SASA", 
    "HEKTS", "BIMAS", "PGSUS", "FROTO", "TOASO", "KOZAL", "PETKM", "KRDMD", 
    "ASELS", "TAVHL", "ARCLK", "ODAS", "ZOREN", "ENKAI", "YKBNK", "VAKBN", 
    "HALKB", "SKBNK", "ALARK", "OYAKC", "SISE", "VESTL", "MAVI", "ENJSA"
]

class BistPiyasaTarayici:
    def __init__(self):
        print("🤖 BIST Piyasa Tarayıcı ve Asistan Başlatılıyor...")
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
            "notlar": ["Piyasa taraması aktif."]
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

                # 1. SELAMLAMA VEYA SOHBET
                if any(k in metin for k in ["merhaba", "selam", "nasılsın", "oradasın"]):
                    self.bot.mesaj_gonder("Aleykümselam üstadım! BIST piyasasını taramak ve fırsatları yakalamak için hazır bekliyorum.")

                # 2. GENEL PİYASA / BIST TARKAMASI
                elif "tarama" in metin or "tara" in metin or "fırsat" in metin or "bist" in metin:
                    self.bot.mesaj_gonder(f"🔍 BIST piyasa havuzundaki ({len(BIST_TARAMA_LISTESI)} hisse) tarama başlatıldı! XGBoost modelleri çalıştırılıyor, lütfen bekleyin...")
                    
                    bulunan_firsatlar = 0
                    for hisse in BIST_TARAMA_LISTESI:
                        try:
                            df = self.veri_motoru.hisse_verisi_cek(hisse, periyot="3mo")
                            if df is not None and not df.empty:
                                df_teknik = self.teknik_motor.gostergeleri_hesapla(df)
                                tahmin = self.xgboost_motor.model_egit_ve_tahmin_et(df_teknik)
                                son_fiyat = float(df_teknik['Close'].iloc[-1])
                                sinyal = tahmin.get('sinyal', 'BEKLE')
                                olasilik = tahmin.get('olasilik', 50.0)

                                # Sadece güçlü AL verenleri veya tüm listeyi rapora dökebiliriz
                                if sinyal == "AL" and olasilik >= 55.0:
                                    bulunan_firsatlar += 1
                                    rapor = (f"🚀 **Fırsat Yakalandı! ({hisse})**\n"
                                             f"• Güncel Fiyat: {son_fiyat:.2f} ₺\n"
                                             f"• XGBoost Sinyal: **{sinyal}** (Olasılık: %{olasilik})\n"
                                             f"💡 *Yorum:* Yükseliş potansiyeli yüksek görünüyor.")
                                    self.bot.mesaj_gonder(rapor)
                                    time.sleep(0.5)
                        except Exception as e:
                            print(f"{hisse} taranırken hata: {e}")

                    self.bot.mesaj_gonder(f"✅ Tarama tamamlandı üstadım! Toplam {bulunan_firsatlar} adet güçlü 'AL' sinyali veren hisse tespit edildi.")

                # 3. TEKİL HİSSE ANALİZİ (Örn: THYAO analiz et)
                elif any(h in metin for h in ["analiz", "incele"]) or any(h.lower() in metin for h in BIST_TARAMA_LISTESI):
                    aranan = "THYAO"
                    for h in BIST_TARAMA_LISTESI:
                        if h.lower() in metin:
                            aranan = h
                            break

                    self.bot.mesaj_gonder(f"🔍 `{aranan}` derinlemesine inceleniyor...")
                    df = self.veri_motoru.hisse_verisi_cek(aranan, periyot="3mo")
                    if df is not None and not df.empty:
                        df_teknik = self.teknik_motor.gostergeleri_hesapla(df)
                        tahmin = self.xgboost_motor.model_egit_ve_tahmin_et(df_teknik)
                        son_fiyat = float(df_teknik['Close'].iloc[-1])
                        
                        rapor = (f"📈 **{aranan} Analiz Raporu:**\n"
                                 f"• Güncel Fiyat: {son_fiyat:.2f} ₺\n"
                                 f"• XGBoost Sinyal: **{tahmin.get('sinyal')}** (Olasılık: %{tahmin.get('olasilik')})\n"
                                 f"💡 *Durum:* Teknik göstergeler hesaplandı üstadım.")
                        self.bot.mesaj_gonder(rapor)
                else:
                    self.bot.mesaj_gonder(f"Mesajını aldım üstadım: '{orijinal_metin}'. BIST genel taraması başlatmak için 'tarama yap' yazabilirsin.")

        except Exception as e:
            print(f"Hata: {e}")

if __name__ == "__main__":
    asistan = BistPiyasaTarayici()
    for _ in range(12):
        asistan.mesajlari_isle()
        time.sleep(5)
