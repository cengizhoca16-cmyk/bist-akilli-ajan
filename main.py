# ==========================================
# PROJE ADI: BIST Hibrit Akıllı Ajan
# DOSYA: main.py (Tamamen Telegram Tabanlı Komut & Modül Yöneticisi)
# ==========================================

import os
import time
import requests
from datetime import datetime
from src.veri_cekici import VeriCekici
from src.teknik_ajan import TeknikAnalizAjani
from src.xgboost_motor import XGBoostTahminMotoru
from src.telegram_bot import TelegramBot

class BistHibritAjanMaster:
    def __init__(self):
        print("🤖 BIST Hibrit Akıllı Ajan (Telegram Tam Kontrol Modu) Başlatılıyor...")
        self.portfoy = [{"hisse": "DMRGD", "maliyet": 7.09, "lot": 375, "tarih": "2026-12-01"}]
        self.veri_motoru = VeriCekici()
        self.teknik_motor = TeknikAnalizAjani()
        self.xgboost_motor = XGBoostTahminMotoru()
        
        self.TOKEN = os.getenv("TELEGRAM_TOKEN", "TOKEN_YOK")
        self.CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "CHAT_ID_YOK")
        self.bot = TelegramBot(self.TOKEN, self.CHAT_ID)
        self.son_mesaj_id = 0

    def komutlari_dinle_ve_islet(self):
        """Telegram'dan gelen mesajları sürekli dinler ve komutları uygular."""
        url = f"https://api.telegram.org/bot{self.TOKEN}/getUpdates?offset={self.son_mesaj_id + 1}&timeout=30"
        try:
            response = requests.get(url, timeout=35)
            veri = response.json()
            if not veri.get("ok"):
                return

            for sonuc in veri.get("result", []):
                self.son_mesaj_id = sonuc["update_id"]
                mesaj_objesi = sonuc.get("message", {})
                metin = mesaj_objesi.get("text", "").strip()
                gonderen_id = str(mesaj_objesi.get("from", {}).get("id", ""))

                # Güvenlik: Sadece sizin Telegram ID'nizden gelen komutları kabul eder
                if self.CHAT_ID != "CHAT_ID_YOK" and gonderen_id != str(self.CHAT_ID):
                    continue

                if not metin:
                    continue

                print(f"Alınan Komut: {metin}")

                # 1. HİSSE EKLEME: /ekle THYAO 310 50
                if metin.startswith("/ekle"):
                    parcalar = metin.split()
                    if len(parcalar) == 4:
                        hisse = parcalar[1].upper()
                        fiyat = float(parcalar[2].replace(",", "."))
                        lot = int(parcalar[3])
                        self.portfoy.append({"hisse": hisse, "maliyet": fiyat, "lot": lot})
                        cevap = f"✅ **Portföye Eklendi:**\n• Hisse: `{hisse}`\n• Maliyet: `{fiyat} ₺`\n• Adet: `{lot} Lot`"
                    else:
                        cevap = "⚠️ Hatalı kullanım! Örnek format:\n`/ekle THYAO 310 50`"
                    self.bot.mesaj_gonder(cevap)

                # 2. HİSSE SATMA / ÇIKARMA: /sat DMRGD 7.50
                elif metin.startswith("/sat"):
                    parcalar = metin.split()
                    if len(parcalar) == 3:
                        hisse = parcalar[1].upper()
                        satis_fiyati = float(parcalar[2].replace(",", "."))
                        bulundu = False
                        for p in self.portfoy:
                            if p["hisse"] == hisse:
                                kar_zarar_tl = (satis_fiyati - p["maliyet"]) * p["lot"]
                                kar_zarar_ yuzde = ((satis_fiyati - p["maliyet"]) / p["maliyet"]) * 100
                                self.portfoy.remove(p)
                                cevap = f"💰 **Satış Gerçekleşti:** `{hisse}`\n• Kâr/Zarar: `%{kar_zarar_yuzde:.2f}` (`{kar_zarar_tl:+.2f} ₺`)"
                                bulundu = True
                                break
                        if not bulundu:
                            cevap = f"⚠️ `{hisse}` portföyünüzde bulunamadı."
                    else:
                        cevap = "⚠️ Hatalı kullanım! Örnek format:\n`/sat DMRGD 7.50`"
                    self.bot.mesaj_gonder(cevap)

                # 3. PORTFÖYÜ VE CANLI ANALİZİ GÖRME: /portfoy
                elif metin == "/portfoy" or metin == "/durum":
                    if not self.portfoy:
                        cevap = "ℹ️ Portföyünüzde şu an kayıtlı hisse bulunmuyor."
                        self.bot.mesaj_gonder(cevap)
                    else:
                        self.bot.mesaj_gonder("🔍 Portföy taranıyor, XGBoost ve teknik göstergeler hesaplanıyor...")
                        for p in self.portfoy:
                            hisse = p["hisse"]
                            df = self.veri_motoru.hisse_verisi_cek(hisse, periyot="6mo")
                            if not df.empty:
                                df_teknik = self.teknik_motor.gostergeleri_hesapla(df)
                                tahmin = self.xgboost_motor.model_egit_ve_tahmin_et(df_teknik)
                                son_fiyat = float(df_teknik['Close'].iloc[-1])
                                maliyet = p['maliyet']
                                lot = p['lot']
                                getiri_tl = (son_fiyat - maliyet) * lot
                                getiri_yuzde = ((son_fiyat - maliyet) / maliyet) * 100

                                mesaj = (f"📊 **{hisse} Durum Raporu**\n"
                                         f"• Adet: {lot} Lot | Maliyet: {maliyet} ₺\n"
                                         f"• Güncel Fiyat: {son_fiyat:.2f} ₺\n"
                                         f"• Anlık Kâr/Zarar: %{getiri_yuzde:.2f} ({getiri_tl:+.2f} ₺)\n"
                                         f"• XGBoost Sinyal: **{tahmin['sinyal']}** (Olasılık: %{tahmin['olasilik']})")
                                self.bot.mesaj_gonder(mesaj)

                # 4. YENİ ÖZELLİK / BÖLÜM TALEBİ: /ozellik Hacim patlaması taraması ekle
                elif metin.startswith("/ozellik") or metin.startswith("/eklenti"):
                    talep = metin.replace("/ozellik", "").replace("/eklenti", "").strip()
                    cevap = (f"🛠️ **Modül Talebiniz Alındı:** `{talep}`\n"
                             f"Bu özellik için gereken Python kodunu hazırlayıp onayınıza sunacağım. "
                             f"İstediğiniz zaman bana detay vererek yeni bölümler ekletebilirsiniz.")
                    self.bot.mesaj_gonder(cevap)

                # 5. YARDIM MENÜSÜ: /yardim
                elif metin == "/yardim" or metin == "/komutlar":
                    yardim_mesaji = (
                        "🤖 **BIST Akıllı Ajan Komut Listesi**\n\n"
                        "• `/ekle [Hisse] [Maliyet] [Lot]` -> Portföye hisse ekler\n"
                        "• `/sat [Hisse] [Fiyat]` -> Hissede satış yapar kâr/zararı hesaplar\n"
                        "• `/portfoy` -> Portföydeki hisselerin canlı fiyatını ve XGBoost sinyallerini getirir\n"
                        "• `/ozellik [İstek]` -> Ajana yeni bir tarama veya analiz modülü talep etmenizi sağlar"
                    )
                    self.bot.mesaj_gonder(yardim_mesaji)

        except Exception as e:
            print(f"Komut dinleme hatası: {e}")

if __name__ == "__main__":
    ajan = BistHibritAjanMaster()
    ajan.bot.mesaj_gonder("🤖 Ajan Telegram komut modunda aktif! Artık doğrudan buradan yönetebilirsiniz. Komutlar için `/yardim` yazabilirsiniz.")
    
    # Sürekli komut dinleme döngüsü (GitHub Actions her çalıştığında komutları kontrol eder)
    for _ in range(10):
        ajan.komutlari_dinle_ve_islet()
        time.sleep(3)
