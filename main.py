# ==========================================
# PROJE ADI: BIST Hibrit Akıllı Ajan
# DOSYA: main.py (Doğal Sohbet ve Esnek Komut Modu)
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
        print("🤖 BIST Hibrit Akıllı Ajan (Sohbet Modu) Başlatılıyor...")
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
                metin = mesaj_objesi.get("text", "").strip().lower()
                orijinal_metin = mesaj_objesi.get("text", "").strip()
                gonderen_id = str(mesaj_objesi.get("from", {}).get("id", ""))

                if self.CHAT_ID != "CHAT_ID_YOK" and gonderen_id != str(self.CHAT_ID):
                    continue

                if not metin:
                    continue

                print(f"Alınan Mesaj: {orijinal_metin}")

                # 1. DOĞAL HİSSE EKLEME (Örn: "ekle thyao 310 50" veya "thyao aldım 310 tl 50 lot")
                if "ekle" in metin or "aldım" in metin or "aldim" in metin:
                    parcalar = orijinal_metin.replace(",", ".").split()
                    sayilar = [p for p in parcalar if p.replace('.', '', 1).isdigit()]
                     kelimeler = [p.upper() for p in parcalar if not p.replace('.', '', 1).isdigit() and len(p) > 2]
                    
                    if len(sayilar) >= 2 and kelimeler:
                        hisse = kelimeler[0]
                        fiyat = float(sayilar[0])
                        lot = int(float(sayilar[1]))
                        self.portfoy.append({"hisse": hisse, "maliyet": fiyat, "lot": lot})
                        cevap = (f"Harika! 🤝 {hisse} hissesinden {lot} lotu {fiyat} ₺ maliyetle portföyüne başarıyla kaydettim hocam. "
                                 f"Şimdi bu hisseyi yakından takip ediyor olacağım. Başka eklemek istediğin bir şey var mı?")
                    else:
                        cevap = "Üstadım ekleme yaparken hisse adını, fiyatını ve lot miktarını yazman yeterli. Örneğin: `THYAO 310 50` yazman gibi."
                    self.bot.mesaj_gonder(cevap)

                # 2. DOĞAL SATIŞ / ÇIKARMA (Örn: "sat dmrgd 8.50" veya "dmrgd sattım 8.50")
                elif "sat" in metin:
                    parcalar = orijinal_metin.replace(",", ".").split()
                    sayilar = [p for p in parcalar if p.replace('.', '', 1).isdigit()]
                    kelimeler = [p.upper() for p in parcalar if not p.replace('.', '', 1).isdigit() and len(p) > 2]
                    
                    if sayilar and kelimeler:
                        hisse = kelimeler[0]
                        satis_fiyati = float(sayilar[0])
                        bulundu = False
                        for p in self.portfoy:
                            if p["hisse"] == hisse:
                                kar_zarar_tl = (satis_fiyati - p["maliyet"]) * p["lot"]
                                kar_zarar_yuzde = ((satis_fiyati - p["maliyet"]) / p["maliyet"]) * 100
                                self.portfoy.remove(p)
                                durum_mesaji = "kârda" if kar_zarar_tl >= 0 else "zararda"
                                cevap = (f"İşlem tamamdır! 💰 {hisse} satışını işledim. Bu işlemden %{kar_zarar_yuzde:.2f} ({kar_zarar_tl:+.2f} ₺) {durum_mesaji} ayrıldın. "
                                         f"Harika bir işlem oldu, sıradaki hedefimize bakalım mı?")
                                bulundu = True
                                break
                        if not bulundu:
                            cevap = f"Baktım ama portföyünde `{hisse}` adında kayıtlı bir hisse bulamadım üstadım."
                    else:
                        cevap = "Satış işlemi için hangi hisseyi kaçtan sattığını yazman yeterli. Örnek: `DMRGD sattım 8.50`"
                    self.bot.mesaj_gonder(cevap)

                # 3. PORTFÖY VE SOHBET TARAFI (Örn: "portföy", "durum", "ne durumda")
                elif "portföy" in metin or "portfoy" in metin or "durum" in metin or "nasıl" in metin:
                    if not self.portfoy:
                        self.bot.mesaj_gonder("Şu an portföyün boş görünüyor üstadım, eklemek istediğin hisseleri bana söyleyebilirsin.")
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

                                yorum = "Gidişat gayet güzel, trend pozitif görünüyor." if tahmin['sinyal'] == "AL" else "Şimdilik bir miktar temkinli olmakta fayda var."
                                
                                mesaj = (f"📊 **{hisse} Analiz Notlarım:**\n"
                                         f"• Maliyetin: {maliyet} ₺ | Adet: {lot} Lot\n"
                                         f"• Anlık Fiyat: {son_fiyat:.2f} ₺ (Getiri: %{getiri_yuzde:.2f} / {getiri_tl:+.2f} ₺)\n"
                                         f"• Yapay Zeka (XGBoost) Sinyali: **{tahmin['sinyal']}** (Olasılık: %{tahmin['olasilik']})\n"
                                         f"💡 *Yorumum:* {yorum}")
                                self.bot.mesaj_gonder(mesaj)

                elif "merhaba" in metin or "selam" in metin:
                    self.bot.mesaj_gonder("Aleykümselam üstadım! Buradayım, portföyümüzü ve piyasaları koordine etmeye hazırım. Nasıl yardımcı olmamı istersin?")

        except Exception as e:
            print(f"Hata: {e}")

if __name__ == "__main__":
    ajan = BistHibritAjanMaster()
    for _ in range(12):
        ajan.komutlari_dinle_ve_islet()
        time.sleep(5)
