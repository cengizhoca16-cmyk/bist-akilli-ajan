# ==========================================
# PROJE ADI: BIST Hibrit Akıllı Ajan
# DOSYA: main.py (Hafızalı ve Sohbet Eden Akıllı Asistan)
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

PORTFOY_DOSYASI = "portfoy.json"

class BistHibritAjanMaster:
    def __init__(self):
        print("🤖 BIST Akıllı Asistan (Sohbet & Hafıza Modu) Başlatılıyor...")
        self.portfoy = self.portfoy_yukle()
        self.veri_motoru = VeriCekici()
        self.teknik_motor = TeknikAnalizAjani()
        self.xgboost_motor = XGBoostTahminMotoru()
        
        self.TOKEN = os.getenv("TELEGRAM_TOKEN", "TOKEN_YOK")
        self.CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "CHAT_ID_YOK")
        self.bot = TelegramBot(self.TOKEN, self.CHAT_ID)
        self.son_mesaj_id = 0

    def portfoy_yukle(self):
        """Hafıza dosyasından portföyü okur (Hafıza sorunu yaşanmaz)."""
        if os.path.exists(PORTFOY_DOSYASI):
            try:
                with open(PORTFOY_DOSYASI, "r", encoding="utf-8") as f:
                    return json.load(f)
            except:
                pass
        # Varsayılan başlangıç
        return [{"hisse": "DMRGD", "maliyet": 7.09, "lot": 375, "tarih": "2026-12-01"}]

    def portfoy_kaydet(self):
        """Yapılan değişiklikleri hafıza dosyasına kalıcı olarak yazar."""
        try:
            with open(PORTFOY_DOSYASI, "w", encoding="utf-8") as f:
                json.dump(self.portfoy, f, ensure_ascii=False, indent=4)
        except Exception as e:
            print(f"Hafıza kayıt hatası: {e}")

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

                # 1. AKILLI ALIM / EKLEME SOHBETİ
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
                        
                        self.portfoy.append({"hisse": hisse, "maliyet": fiyat, "lot": lot})
                        self.portfoy_kaydet() # Hafızaya kaydet
                        cevap = (f"Harika haber üstadım! 🤝 `{hisse}` hissesinden `{lot} lot`u `{fiyat} ₺` maliyetle portföyüme kaydettim. "
                                 f"Artık bu hisseyi 7/24 takip ediyor olacağım, aklın arkasında kalmasın.")
                    else:
                        cevap = "Üstadım ekleme yapmak istediğinde normal bir cümle kurabilirsin, örneğin: `DMRGD hissesinden 375 adet 7.09 maliyetle aldım` demen yeterli."
                    self.bot.mesaj_gonder(cevap)

                # 2. AKILLI SATIŞ SOHBETİ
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
                                self.portfoy_kaydet() # Hafızayı güncelle
                                
                                durum = "kârla" if kar_zarar_tl >= 0 else "zararla"
                                cevap = (f"İşlemi işledim üstadım! 💰 `{hisse}` hisseni başarıyla portföyden çıkardım. "
                                         f"Bu hamleden %{kar_zarar_yuzde:.2f} ({kar_zarar_tl:+.2f} ₺) {durum} ayrıldın. Tebrikler, sıradaki fırsatlara odaklanalım.")
                                bulundu = True
                                break
                        if not bulundu:
                            cevap = f"Baktım ama portföyümde `{hisse}` adında kayıtlı bir hisse bulamadım üstadım."
                    else:
                        cevap = "Satış için hangi hisseyi kaçtan sattığını yazman yeterli üstadım. Örnek: `DMRGD sattım 8.50`"
                    self.bot.mesaj_gonder(cevap)

                # 3. PORTFÖY VE ANLIK SOHBET / DURUM SORGULAMA
                elif "portföy" in metin or "portfoy" in metin or "durum" in metin or "nasıl" in metin or "bilgi" in metin or metin == "/portfoy":
                    if not self.portfoy:
                        self.bot.mesaj_gonder("Şu an portföyümüz tamamen boş görünüyor üstadım, eklemek istediğin bir hisse var mı?")
                    else:
                        self.bot.mesaj_gonder("Hemen portföyümüzü masaya yatırıyorum, piyasa verilerini ve yapay zeka sinyallerini çekip geliyorum...")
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

                                if tahmin['sinyal'] == "AL":
                                    yorum = "Grafik ve yapay zeka modelimiz oldukça güçlü duruyor, yön yukarı görünüyor."
                                elif tahmin['sinyal'] == "SAT":
                                    yorum = "Göstergelerde bir miktar yorulma var, dikkatli olmakta fayda var üstadım."
                                else:
                                    yorum = "Şimdilik yön arayışında, yatay ve temkinli seyrediyor."

                                mesaj = (f"📊 **{hisse} Piyasaya Bakış & Analizim:**\n"
                                         f"• Maliyetin: {maliyet} ₺ | Adet: {lot} Lot\n"
                                         f"• Anlık Fiyat: {son_fiyat:.2f} ₺\n"
                                         f"• Anlık Durum: %{getiri_yuzde:.2f} ({getiri_tl:+.2f} ₺)\n"
                                         f"• Yapay Zeka (XGBoost) Sinyali: **{tahmin['sinyal']}** (Olasılık: %{tahmin['olasilik']})\n"
                                         f"💡 *Yorumum:* {yorum}")
                                self.bot.mesaj_gonder(mesaj)

                elif "merhaba" in metin or "selam" in metin:
                    self.bot.mesaj_gonder("Aleykümselam üstadım! Buradayım, tüm verileri ve portföyümüzü hafızamda tutuyorum. Nasıl yardımcı olmamı istersin?")

        except Exception as e:
            print(f"Hata: {e}")

if __name__ == "__main__":
    ajan = BistHibritAjanMaster()
    for _ in range(12):
        ajan.komutlari_dinle_ve_islet()
        time.sleep(5)
