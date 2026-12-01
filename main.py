# ==========================================
# PROJE ADI: BIST Hibrit Akıllı Ajan
# DOSYA: main.py (Kesin Esnek Komut ve Sohbet Yöneticisi)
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
        print("🤖 BIST Hibrit Akıllı Ajan Başlatılıyor...")
        # Portföy listemiz (DMRGD başlangıç olarak kayıtlı)
        self.portfoy = [{"hisse": "DMRGD", "maliyet": 7.09, "lot": 375, "tarih": "2026-12-01"}]
        self.veri_motoru = VeriCekici()
        self.teknik_motor = TeknikAnalizAjani()
        self.xgboost_motor = XGBoostTahminMotoru()
        
        self.TOKEN = os.getenv("TELEGRAM_TOKEN", "TOKEN_YOK")
        self.CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "CHAT_ID_YOK")
        self.bot = TelegramBot(self.TOKEN, self.CHAT_ID)
        self.son_mesaj_id = 0

    def komutlari_dinle_ve_islet(self):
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

                # 1. HİSSE EKLEME / ALIM (Esnek Algılama)
                if "ekle" in metin or "aldım" in metin or "aldim" in metin or metin.startswith("/ekle"):
                    parcalar = orijinal_metin.replace(",", ".").replace("/ekle", "").split()
                    
                    # Sayıları ve olası hisse kodunu ayıkla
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
                        # Hangisi lot, hangisi fiyat akıllıca tahmin edelim
                        if sayilar[0] > 100:  # İlk sayı büyükse muhtemelen lot miktarıdır
                            lot = int(sayilar[0])
                            fiyat = sayilar[1]
                        else:  # İlk sayı küçükse muhtemelen fiyattır
                            fiyat = sayilar[0]
                            lot = int(sayilar[1]) if len(sayilar) > 1 else 1

                        self.portfoy.append({"hisse": hisse, "maliyet": fiyat, "lot": lot})
                        cevap = (f"Harika bir işlem! 🤝 `{hisse}` hissesinden `{lot} lot`u `{fiyat} ₺` maliyetle portföyüne başarıyla ekledim üstadım. "
                                 f"Şu an anlık olarak takip ediyorum.")
                    else:
                        cevap = "Üstadım ekleme yaparken şu formatı kullanman yeterli: `/ekle DMRGD 375 7.09` veya `DMRGD 375 lot 7.09`"
                    self.bot.mesaj_gonder(cevap)

                # 2. HİSSE SATIŞI (Esnek Algılama)
                elif "sat" in metin:
                    parcalar = orijinal_metin.replace(",", ".").replace("/sat", "").split()
                    sayilar = [float(p.replace('₺', '')) for p in parcalar if p.replace('₺', '').replace('.', '', 1).isdigit()]
                    kelimeler = [p.upper() for p in parcalar if not p.replace('.', '', 1).isdigit() and len(p) > 1]
                    
                    if sayilar and kelimeler:
                        hisse = kelimeler[0]
                        satis_fiyati = sayilar[0]
                        bulundu = False
                        for p in self.portfoy:
                            if p["hisse"] == hisse:
                                kar_zarar_tl = (satis_fiyati - p["maliyet"]) * p["lot"]
                                kar_zarar_yuzde = ((satis_fiyati - p["maliyet"]) / p["maliyet"]) * 100
                                self.portfoy.remove(p)
                                durum = "kârda" if kar_zarar_tl >= 0 else "zararda"
                                cevap = (f"İşlem tamamdır üstadım! 💰 `{hisse}` satışını işledim. "
                                         f"Bu işlemden %{kar_zarar_yuzde:.2f} ({kar_zarar_tl:+.2f} ₺) {durum} ayrıldın.")
                                bulundu = True
                                break
                        if not bulundu:
                            cevap = f"Baktım ama portföyünde `{hisse}` adında kayıtlı bir hisse bulamadım."
                    else:
                        cevap = "Satış için örnek format: `/sat DMRGD 8.50` veya `DMRGD sattım 8.50`"
                    self.bot.mesaj_gonder(cevap)

                # 3. PORTFÖY GÖRÜNTÜLEME VE CANLI ANALİZ
                elif "portföy" in metin or "portfoy" in metin or "durum" in metin or "ne durumda" in metin or metin == "/portfoy":
                    if not self.portfoy:
                        self.bot.mesaj_gonder("Şu an portföyün boş görünüyor üstadım.")
                    else:
                        self.bot.mesaj_gonder("Hemen portföyünü tarıyorum, piyasa verilerini ve yapay zeka sinyallerini derleyip getiriyorum...")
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

                                yorum = "Trend gayet olumlu, görünüm güçlü." if tahmin['sinyal'] == "AL" else "Piyasada bir miktar temkinli olmakta fayda var."

                                mesaj = (f"📊 **{hisse} Canlı Durum Raporu:**\n"
                                         f"• Maliyet: {maliyet} ₺ | Adet: {lot} Lot\n"
                                         f"• Güncel Fiyat: {son_fiyat:.2f} ₺\n"
                                         f"• Anlık Getiri: %{getiri_yuzde:.2f} ({getiri_tl:+.2f} ₺)\n"
                                         f"• XGBoost Sinyal: **{tahmin['sinyal']}** (Olasılık: %{tahmin['olasilik']})\n"
                                         f"💡 *Yorumum:* {yorum}")
                                self.bot.mesaj_gonder(mesaj)

                elif "merhaba" in metin or "selam" in metin:
                    self.bot.mesaj_gonder("Aleykümselam üstadım! Buradayım, portföyümüzü ve piyasaları koordine etmeye hazırım.")

        except Exception as e:
            print(f"Hata: {e}")

if __name__ == "__main__":
    ajan = BistHibritAjanMaster()
    for _ in range(12):
        ajan.komutlari_dinle_ve_islet()
        time.sleep(5)
