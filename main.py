# ==========================================
# PROJE ADI: BIST Hibrit Akıllı Ajan
# DOSYA: main.py (Genişletilmiş BIST Piyasa Tarama Sürümü)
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

# Borsa İstanbul'un en geniş likit tarama havuzu (Yüzlerce hisselik geniş liste)
BIST_GENIS_TARSMA_LISTESI = [
    "THYAO", "GARAN", "AKBNK", "ISCTR", "EREGL", "KCHOL", "TUPRS", "SASA", 
    "HEKTS", "BIMAS", "PGSUS", "FROTO", "TOASO", "KOZAL", "PETKM", "KRDMD", 
    "ASELS", "TAVHL", "ARCLK", "ODAS", "ZOREN", "ENKAI", "YKBNK", "VAKBN", 
    "HALKB", "SKBNK", "ALARK", "OYAKC", "SISE", "VESTL", "MAVI", "ENJSA",
    "ASTOR", "REEDR", "OBAMS", "MGROS", "BRYAT", "ECILC", "EGEEN", "ECZYT",
    "GESAN", "KONTR", "ALFAS", "CATES", "BEGYO", "AGROT", "MEGMT", "TABGD",
    "KAYSE", "DMRGD", "KBORU", "LMKDC", "ENERY", "FZLGY", "HRKET", "VAKKO",
    "SOKM", "KMPUR", "CWENE", "SDTTR", "GLYHO", "IPEKE", "KOZAA", "OYLUM"
]

class BistKapsamliTarayici:
    def __init__(self):
        print("🤖 BIST Kapsamlı Piyasa Tarayıcı Başlatılıyor...")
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
            "notlar": ["Geniş piyasa taraması aktif."]
        }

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
                    self.bot.mesaj_gonder("Aleykümselam üstadım! Genişletilmiş BIST havuzunu taramak için emrindeyim.")

                # 2. BIST GENEL PİYASA TARAMASI
                elif "tarama" in metin or "tara" in metin or "fırsat" in metin or "bist" in metin:
                    toplam_hisse = len(BIST_GENIS_TARSMA_LISTESI)
                    self.bot.mesaj_gonder(f"🔍 Geniş BIST havuzundaki ({toplam_hisse} hisse) tarama başlatıldı! XGBoost modelleri sırayla taranıyor...")
                    
                    bulunan_firsatlar = 0
                    for hisse in BIST_GENIS_TARSMA_LISTESI:
                        try:
                            df = self.veri_motoru.hisse_verisi_cek(hisse, periyot="3mo")
                            if df is not None and not df.empty:
                                df_teknik = self.teknik_motor.gostergeleri_hesapla(df)
                                tahmin = self.xgboost_motor.model_egit_ve_tahmin_et(df_teknik)
                                son_fiyat = float(df_teknik['Close'].iloc[-1])
                                sinyal = tahmin.get('sinyal', 'BEKLE')
                                olasilik = tahmin.get('olasilik', 50.0)

                                # Eşik değerini esneterek potansiyel fırsatları kaçırmayalım
                                if sinyal == "AL" or olasilik >= 52.0:
                                    bulunan_firsatlar += 1
                                    rapor = (f"🚀 **Fırsat Tespiti ({hisse})**\n"
                                             f"• Güncel Fiyat: {son_fiyat:.2f} ₺\n"
                                             f"• XGBoost Sinyal: **{sinyal}** (Olasılık: %{olasilik})\n"
                                             f"💡 *Değerlendirme:* Tarama havuzunda öne çıkan hareket.")
                                    self.bot.mesaj_gonder(rapor)
                                    time.sleep(0.3)
                        except Exception as e:
                            print(f"{hisse} taranırken hata: {e}")

                    self.bot.mesaj_gonder(f"✅ Geniş piyasa taraması tamamlandı üstadım! Toplam {bulunan_firsatlar} adet potansiyel fırsat raporlandı.")

                # 3. TEKİL HİSSE ANALİZİ
                elif any(h in metin for h in ["analiz", "incele"]) or any(h.lower() in metin for h in BIST_GENIS_TARSMA_LISTESI):
                    aranan = "THYAO"
                    for h in BIST_GENIS_TARSMA_LISTESI:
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
                                 f"• XGBoost Sinyal: **{tahmin.get('sinyal')}** (Olasılık: %{tahmin.get('olasilik')})")
                        self.bot.mesaj_gonder(rapor)
                else:
                    self.bot.mesaj_gonder(f"Mesajını aldım üstadım: '{orijinal_metin}'. Geniş piyasa taraması başlatmak için 'geniş tarama yap' yazabilirsin.")

        except Exception as e:
            print(f"Hata: {e}")

if __name__ == "__main__":
    asistan = BistKapsamliTarayici()
    for _ in range(12):
        asistan.mesajlari_isle()
        time.sleep(5)
