# ==========================================
# PROJE ADI: BIST Hibrit Akıllı Ajan
# DOSYA: main.py (Tamamen Doğal Sohbet ve Muhakeme Modu)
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

class BistDogalAsistan:
    def __init__(self):
        print("🤖 BIST Doğal Sohbet Asistanı Başlatılıyor...")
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
                return

            sonuclar = veri.get("result", [])
            if not sonuclar:
                return

            en_son = sonuclar[-1]
            mesaj_objesi = en_son.get("message", {})
            orijinal_metin = mesaj_objesi.get("text", "").strip()
            metin = orijinal_metin.lower()
            gonderen_id = str(mesaj_objesi.get("from", {}).get("id", ""))

            if self.CHAT_ID != "CHAT_ID_YOK" and gonderen_id != str(self.CHAT_ID):
                return

            print(f"İşlenen Mesaj: {orijinal_metin}")

            # 1. DOĞAL SOHBET VE HAL HATIR SORMA
            if any(k kelime in metin for k in ["merhaba", "selam", "nasılsın", "ne haber", "oradasın"]):
                self.bot.mesaj_gonder("Aleykümselam üstadım! Buradayım, tüm hafızamız ve XGBoost modellerimizle emrindeyim. Portföyümüzü konuşabilir ya da piyasalar hakkında dilediğini sorabilirsin.")

            # 2. HİSSE EKLEME VEYA ALIM (Doğal Cümle Algılama)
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
                    self.bot.mesaj_gonder(f"Harika üstadım! 🤝 `{hisse}` hissesinden `{lot} lot`u `{fiyat} ₺` maliyetle portföy hafızama kaydettim. Artık sürekli gözüm üstünde olacak.")
                else:
                    self.bot.mesaj_gonder("Not ettim üstadım ancak lot ve fiyatı tam anlayamadım. Normal bir şekilde 'THYAO 310 lot 50 liradan aldım' gibi yazman yeterli.")

            # 3. GENEL DURUM, TARAMA VE PORTFÖY SOHBETİ (Varsayılan Akıllı Yanıt)
            else:
                portfoy_listesi = self.hafiza.get("portfoy", [])
                if not portfoy_listesi:
                    self.bot.mesaj_gonder(f"Üstadım mesajını aldım: '{orijinal_metin}'. Ancak hafızamda kayıtlı aktif bir hisse yok. Bana hisse ekleyerek başlayabilirsin.")
                else:
                    self.bot.mesaj_gonder(f"Anladım üstadım, hemen portföyümüzü ve piyasayı masaya yatırıyorum...")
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
                                yorum = "Piyasa ve teknik göstergeler oldukça güçlü duruyor, yönümüz yukarı."
                            elif tahmin['sinyal'] == "SAT":
                                yorum = "Bir miktar yorulma sinyali var, kar realizasyonu düşünülebilir."
                            else:
                                yorum = "Şimdilik yatay bir seyir izliyor, sabırla takip ediyoruz."

                            rapor = (f"📊 **{hisse} Analiz & Muhakemem:**\n"
                                     f"• Maliyetin: {maliyet} ₺ | Lot: {lot}\n"
                                     f"• Güncel Fiyat: {son_fiyat:.2f} ₺ (Getiri: %{getiri_yuzde:.2f})\n"
                                     f"• XGBoost Sinyal: **{tahmin['sinyal']}** (Olasılık: %{tahmin['olasilik']})\n"
                                     f"💡 *Yorumum:* {yorum}")
                            self.bot.mesaj_gonder(rapor)

        except Exception as e:
            print(f"Çalışma Hatası: {e}")

if __name__ == "__main__":
    asistan = BistDogalAsistan()
    asistan.calis()
