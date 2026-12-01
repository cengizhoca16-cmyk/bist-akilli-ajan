# ==========================================
# PROJE ADI: BIST Hibrit Akıllı Ajan
# DOSYA: main.py (Muhakeme Yapan ve Hafızalı Portföy Asistanı)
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
        print("🤖 BIST Muhakeme ve Hafıza Asistanı Başlatılıyor...")
        self.hafiza = self.hafiza_yukle()
        self.veri_motoru = VeriCekici()
        self.teknik_motor = TeknikAnalizAjani()
        self.xgboost_motor = XGBoostTahminMotoru()
        
        self.TOKEN = os.getenv("TELEGRAM_TOKEN", "TOKEN_YOK")
        self.CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "CHAT_ID_YOK")
        self.bot = TelegramBot(self.TOKEN, self.CHAT_ID)
        self.son_mesaj_id = 0

    def hafiza_yukle(self):
        """Geçmiş tüm portföyü, işlemleri ve notları hafızadan yükler."""
        if os.path.exists(HAFIZA_DOSYASI):
            try:
                with open(HAFIZA_DOSYASI, "r", encoding="utf-8") as f:
                    return json.load(f)
            except:
                pass
        # Varsayılan başlangıç hafızası
        return {
            "portfoy": [{"hisse": "DMRGD", "maliyet": 7.09, "lot": 375, "tarih": "2026-12-01"}],
            "gecmis_islemler": [],
            "notlar": ["DMRGD stratejik olarak takip ediliyor."]
        }

    def hafiza_kaydet(self):
        """Değişiklikleri kalıcı olarak hafızaya kaydeder."""
        try:
            with open(HAFIZA_DOSYASI, "w", encoding="utf-8") as f:
                json.dump(self.hafiza, f, ensure_ascii=False, indent=4)
        except Exception as e:
            print(f"Hafıza kayıt hatası: {e}")

    def komutlari_dinle_ve_muhakeme_et(self):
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

                # 1. HİSSE EKLEME VE HAFIZAYA KAYIT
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
                        
                        cevap = (f"Not ettim üstadım! 🧠✍️ `{hisse}` hissesinden `{lot} lot`u `{fiyat} ₺` maliyetle portföy hafızama işledim. "
                                 f"Geçmiş kararlarımızla harmanlayarak bundan sonraki hamleleri birlikte planlayacağız.")
                    else:
                        cevap = "Üstadım ekleme yapmak için normal cümle kurabilirsin: `THYAO 310 lot 50` gibi."
                    self.bot.mesaj_gonder(cevap)

                # 2. SATIŞ VE MUHAKEME (Kâr/Zarar Analizi)
                elif "sat" in metin:
                    parcalar = orijinal_metin.replace(",", ".").replace("/sat", "").split()
                    sayilar = [float(p.replace('₺', '')) for p in parcalar if p.replace('₺', '').replace('.', '', 1).isdigit()]
                    kelimeler = [p.upper() for p in parcalar if not p.replace('.', '', 1).isdigit() and len(p>1)]
                    
                    if sayilar and kelimeler:
                        hisse = kelimeler[0]
                        satis_fiyati = sayilar[0]
                        bulundu = False
                        for p in self.hafiza["portfoy"]:
                            if p["hisse"] == hisse:
                                maliyet = p["maliyet"]
                                lot = p["lot"]
                                kar_zarar_tl = (satis_fiyati - maliyet) * lot
                                kar_zarar_yuzde = ((satis_fiyati - maliyet) / maliyet) * 100
                                
                                self.hafiza["portfoy"].remove(p)
                                self.hafiza["gecmis_islemler"].append(f"{hisse}: {satis_fiyati} ₺ ile satıldı (%{kar_zarar_yuzde:.2f}).")
                                self.hafiza_kaydet()
                                
                                durum = "kârla 🚀" if kar_zarar_tl >= 0 else "zararla ⚠️"
                                cevap = (f"İşlemi hafızama işledim üstadım. 📊 `{hisse}` satışından %{kar_zarar_yuzde:.2f} "
                                         f"({kar_zarar_tl:+.2f} ₺) {durum} ayrıldık. Bu hamlenin portföy tarihimizdeki etkisini kaydettim.")
                                bulundu = True
                                break
                        if not bulundu:
                            cevap = f"Hafızamı taradım ancak portföyümde `{hisse}` adına kayıtlı aktif bir pozisyon bulamadım üstadım."
                    else:
                        cevap = "Satış için örnek: `DMRGD sattım 8.50` yazman yeterli."
                    self.bot.mesaj_gonder(cevap)

                # 3. DERİN MUHAKEME VE PORTFÖY ANALİZİ
                elif "portföy" in metin or "portfoy" in metin or "durum" in metin or "analiz" in metin or "yorum" in metin:
                    if not self.hafiza["portfoy"]:
                        self.bot.mesaj_gonder("Hafızamda şu an aktif kayıtlı bir portföy görünmüyor üstadım.")
                    else:
                        self.bot.mesaj_gonder("🧠 Hafızamı yüklüyorum, piyasa verilerini ve geçmiş stratejilerimizi tarayıp derinlemesine muhakeme yapıyorum...")
                        
                        toplam_maliyet_tl = 0
                        toplam_deger_tl = 0
                        
                        for p in self.hafiza["portfoy"]:
                            hisse = p["hisse"]
                            df = self.veri_motoru.hisse_verisi_cek(hisse, periyot="6mo")
                            if not df.empty:
                                df_teknik = self.teknik_motor.gostergeleri_hesapla(df)
                                tahmin = self.xgboost_motor.model_egit_ve_tahmin_et(df_teknik)
                                son_fiyat = float(df_teknik['Close'].iloc[-1])
                                maliyet = p['maliyet']
                                lot = p['lot']
                                
                                poz_maliyet = maliyet * lot
                                poz_deger = son_fiyat * lot
                                toplam_maliyet_tl += poz_maliyet
                                toplam_deger_tl += poz_deger
                                
                                getiri_yuzde = ((son_fiyat - maliyet) / maliyet) * 100
                                
                                # Derin Muhakeme Üretimi
                                if tahmin['sinyal'] == "AL" and getiri_yuzde > 0:
                                    muhakeme = "Maliyetin altındayız/üstündeyiz ancak trend ve yapay zeka olasılığı çok güçlü; pozisyonu korumak mantıklı görünüyor."
                                elif tahmin['sinyal'] == "SAT":
                                    muhakeme = "Göstergelerde yorulma sinyali var, kârı korumak veya stop seviyesini gözden geçirmek akıllıca olabilir."
                                else:
                                    muhakeme = "Piyasada yön arayışı hâkim, sabırla bekleyip seyrini izlemeliyiz."

                                rapor = (f"📊 **{hisse} Muhakeme Raporu:**\n"
                                         f"• Maliyet: {maliyet} ₺ | Lot: {lot}\n"
                                         f"• Güncel Fiyat: {son_fiyat:.2f} ₺ (Getiri: %{getiri_yuzde:.2f})\n"
                                         f"• XGBoost Sinyal: **{tahmin['sinyal']}** (Olasılık: %{tahmin['olasilik']})\n"
                                         f"💡 *Stratejik Muhakemem:* {muhakeme}")
                                self.bot.mesaj_gonder(rapor)

                        # Genel Portföy Özeti
                        if toplam_maliyet_tl > 0:
                            genel_getiri_tl = toplam_deger_tl - toplam_maliyet_tl
                            genel_getiri_yuzde = (genel_getiri_tl / toplam_maliyet_tl) * 100
                            ozet = (f"📈 **Genel Portföy Muhakemesi:**\n"
                                    f"• Toplam Yatırım: {toplam_maliyet_tl:.2f} ₺\n"
                                    f"• Güncel Değer: {toplam_deger_tl:.2f} ₺\n"
                                    f"• Toplam Kâr/Zarar: %{genel_getiri_yuzde:.2f} ({genel_getiri_tl:+.2f} ₺)")
                            self.bot.mesaj_gonder(ozet)

                elif "merhaba" in metin or "selam" in metin:
                    self.bot.mesaj_gonder("Aleykümselam üstadım! Tüm geçmişimizi, portföy hafızamızı ve stratejilerimizi taze tutuyorum. Nasıl bir hamle yapalım?")

        except Exception as e:
            print(f"Hata: {e}")

if __name__ == "__main__":
    asistan = BistMuhakemeAsistani()
    for _ in range(12):
        asistan.komutlari_dinle_ve_muhakeme_et()
        time.sleep(5)
