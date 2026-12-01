# ==========================================
# PROJE ADI: BIST Hibrit Akıllı Ajan
# DOSYA: main.py (Telegram Komut Dinleyicili Sürüm)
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
        print("🤖 BIST Hibrit Akıllı Ajan (Telegram Komut Modu) Başlatılıyor...")
        self.portfoy = [{"hisse": "DMRGD", "maliyet": 7.09, "lot": 375, "tarih": "2026-12-01"}]
        self.veri_motoru = VeriCekici()
        self.teknik_motor = TeknikAnalizAjani()
        self.xgboost_motor = XGBoostTahminMotoru()
        
        self.TOKEN = os.getenv("TELEGRAM_TOKEN", "TOKEN_YOK")
        self.CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "CHAT_ID_YOK")
        self.bot = TelegramBot(self.TOKEN, self.CHAT_ID)
        self.son_mesaj_id = 0

    def komutlari_isle(self):
        """Telegram'dan gelen mesajları dinler ve komutları çalıştırır."""
        url = f"https://api.telegram.org/bot{self.TOKEN}/getUpdates?offset={self.son_mesaj_id + 1}"
        try:
            response = requests.get(url, timeout=10)
            veri = response.json()
            if not veri.get("ok"):
                return

            for sonuc in veri.get("result", []):
                self.son_mesaj_id = sonuc["update_id"]
                mesaj_objesi = sonuc.get("message", {})
                metin = mesaj_objesi.get("text", "").strip()
                gonderen_id = str(mesaj_objesi.get("from", {}).get("id", ""))

                # Sadece sizin Chat ID'nizden gelen komutları işle (Güvenlik)
                if gonderen_id != str(self.CHAT_ID) and self.CHAT_ID != "CHAT_ID_YOK":
                    continue

                if metin.startswith("/ekle"):
                    # Örnek kullanım: /ekle THYAO 310 50
                    parcalar = metin.split()
                    if len(parcalar) == 4:
                        hisse = parcalar[1].upper()
                        fiyat = float(parcalar[2].replace(",", "."))
                        lot = int(parcalar[3])
                        self.portfoy.append({"hisse": hisse, "maliyet": fiyat, "lot": lot})
                        cevap = f"✅ Başarıyla Eklendi:\n**{hisse}** | Maliyet: {fiyat} ₺ | Adet: {lot} Lot"
                    else:
                        cevap = "⚠️ Hatalı kullanım! Örnek: `/ekle THYAO 310 50`"
                    self.bot.mesaj_gonder(cevap)

                elif metin.startswith("/sat"):
                    # Örnek kullanım: /sat THYAO 325
                    parcalar = metin.split()
                    if len(parcalar) == 3:
                        hisse = parcalar[1].upper()
                        satis_fiyati = float(parcalar[2].replace(",", "."))
                        bulundu = False
                        for p in self.portfoy:
                            if p["hisse"] == hisse:
                                kar_zarar = (satis_fiyati - p["maliyet"]) * p["lot"]
                                kar_ yuzde = ((satis_fiyati - p["maliyet"]) / p["maliyet"]) * 100
                                self.portfoy.remove(p)
                                cevap = f"💰 Satış Gerçekleşti: **{hisse}**\nKâr/Zarar: %{kar_yuzde:.2f} ({kar_zarar:+.2f} ₺)"
                                bulundu = True
                                break
                        if not bulundu:
                            cevap = f"⚠️ {hisse} portföyünüzde bulunamadı."
                    else:
                        cevap = "⚠️ Hatalı kullanım! Örnek: `/sat THYAO 325`"
                    self.bot.mesaj_gonder(cevap)

                elif metin == "/portfoy" or metin == "/durum":
                    if not self.portfoy:
                        cevap = "ℹ️ Portföyünüzde şu an hiç hisse yok."
                    else:
                        cevap = "📊 **Güncel Portföyünüz:**\n"
                        for p in self.portfoy:
                            cevap += f"- {p['hisse']}: {p['lot']} Lot | Maliyet: {p['maliyet']} ₺\n"
                    self.bot.mesaj_gonder(cevap)

        except Exception as e:
            print(f"Dinleme hatası: {e}")

if __name__ == "__main__":
    ajan = BistHibritAjanMaster()
    ajan.bot.mesaj_gonder("🤖 Ajan komut dinleme modunda aktif! Artık Telegram'dan /ekle, /sat ve /portfoy yazabilirsiniz.")
    
    # Test amaçlı komut dinleyiciyi döngüye sokalım
    for _ in range(3):  # GitHub Actions her çalışmasında döngüyü kontrol eder
        ajan.komutlari_isle()
        time.sleep(2)
