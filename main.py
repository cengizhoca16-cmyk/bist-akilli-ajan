# ==========================================
# PROJE ADI: BIST Hibrit Akıllı Ajan
# DOSYA: main.py (Dinamik Kriter & Gerçek Tarama Motoru)
# ==========================================

import os
import re
import json
import time
import requests
import pandas as pd
from datetime import datetime
from src.veri_cekici import VeriCekici
from src.teknik_ajan import TeknikAnalizAjani
from src.xgboost_motor import XGBoostTahminMotoru
from src.telegram_bot import TelegramBot

HAFIZA_DOSYASI = "hafiza.json"

BIST_TARAMA_LISTESI = [
    "THYAO", "GARAN", "AKBNK", "ISCTR", "EREGL", "KCHOL", "TUPRS", "SASA",
    "HEKTS", "BIMAS", "PGSUS", "FROTO", "TOASO", "KOZAL", "PETKM", "KRDMD",
    "ASELS", "TAVHL", "ARCLK", "ODAS", "ZOREN", "ENKAI", "YKBNK", "VAKBN",
    "HALKB", "SKBNK", "ALARK", "OYAKC", "SISE", "VESTL", "MAVI", "ENJSA",
    "ASTOR", "REEDR", "OBAMS", "MGROS", "BRYAT", "ECILC", "EGEEN", "ECZYT",
    "GESAN", "KONTR", "ALFAS", "SOKM", "CWENE", "SDTTR", "KOZAA", "DMRGD"
]

class BistAkilliTaramaAjan:
    def __init__(self):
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
            "gecmis_islemler": []
        }

    def hafiza_kaydet(self):
        try:
            with open(HAFIZA_DOSYASI, "w", encoding="utf-8") as f:
                json.dump(self.hafiza, f, ensure_ascii=False, indent=4)
        except Exception as e:
            print(f"Hafıza kayıt hatası: {e}")

    def rsi_hesapla(self, df, periyot=14):
        delta = df['Close'].diff()
        gain = (delta.where(delta > 0, 0)).rolling(window=periyot).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=periyot).mean()
        rs = gain / loss
        return 100 - (100 / (1 + rs))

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

                # 1. KRİTER BAZLI TEKNİK TARAMA (RSI, EMA, HACİM)
                if "rsi" in metin or "ema" in metin or "hacim" in metin:
                    self.bot.mesaj_gonder(f"⚙️ Özel kriter taraması başlatıldı: *'{orijinal_metin}'*\nHisseler tek tek hesaplanıyor, lütfen bekleyin...")
                    
                    sayilar = [float(s) for s in re.findall(r'\d+(?:\.\d+)?', metin)]
                    eslesenler = []

                    for hisse in BIST_TARAMA_LISTESI:
                        try:
                            df = self.veri_motoru.hisse_verisi_cek(hisse, periyot="6mo")
                            if df is None or df.empty or len(df) < 20:
                                continue

                            son_fiyat = float(df['Close'].iloc[-1])
                            son_hacim = float(df['Volume'].iloc[-1])
                            rsi_seri = self.rsi_hesapla(df)
                            son_rsi = float(rsi_seri.iloc[-1]) if not pd.isna(rsi_seri.iloc[-1]) else 50.0

                            # RSI Kriteri
                            if "rsi" in metin:
                                alt = sayilar[0] if len(sayilar) >= 1 else 50
                                ust = sayilar[1] if len(sayilar) >= 2 else 60
                                if alt <= son_rsi <= ust:
                                    eslesenler.append(f"• **{hisse}**: Fiyat {son_fiyat:.2f} ₺ | RSI: **{son_rsi:.1f}**")

                            # EMA Kriteri
                            elif "ema" in metin:
                                periyot = int(sayilar[0]) if sayilar else 5
                                ema_val = float(df['Close'].ewm(span=periyot, adjust=False).mean().iloc[-1])
                                if son_fiyat > ema_val:
                                    fark = ((son_fiyat - ema_val) / ema_val) * 100
                                    eslesenler.append(f"• **{hisse}**: Fiyat {son_fiyat:.2f} ₺ | EMA({periyot}): {ema_val:.2f} ₺ (+%{fark:.1f})")

                            # Hacim Kriteri
                            elif "hacim" in metin:
                                esik = sayilar[0] if sayilar else 1
                                if "milyon" in metin or "m" in metin:
                                    esik = esik * 1_000_000
                                if son_hacim >= esik:
                                    eslesenler.append(f"• **{hisse}**: Fiyat {son_fiyat:.2f} ₺ | Hacim: **{son_hacim:,.0f}** lot")

                        except Exception as e:
                            continue

                    if eslesenler:
                        sonuc_metni = f"✅ **Kriterine Uyan Hisseler ({len(eslesenler)} adet):**\n\n" + "\n".join(eslesenler[:15])
                        if len(eslesenler) > 15:
                            sonuc_metni += f"\n\n*(İlk 15 hisse gösterildi, toplam {len(eslesenler)} eşleşme)*"
                        self.bot.mesaj_gonder(sonuc_metni)
                    else:
                        self.bot.mesaj_gonder("⚠️ Verilen kriterlere uyan hisse bulunamadı veya piyasa verisi çekilemedi.")

                # 2. GENEL XGBOOST TARAMASI
                elif "tarama" in metin or "tara" in metin or "fırsat" in metin:
                    self.bot.mesaj_gonder(f"🔍 {len(BIST_TARAMA_LISTESI)} hisse üzerinde **1 Yıllık Veri ile XGBoost** taraması başlatıldı...")
                    skorlar = []
                    hata_sayisi = 0

                    for hisse in BIST_TARAMA_LISTESI:
                        try:
                            df = self.veri_motoru.hisse_verisi_cek(hisse, periyot="1y")
                            if df is None or df.empty:
                                hata_sayisi += 1
                                continue
                            df_teknik = self.teknik_motor.gostergeleri_hesapla(df)
                            tahmin = self.xgboost_motor.model_egit_ve_tahmin_et(df_teknik)
                            son_fiyat = float(df_teknik['Close'].iloc[-1])
                            olasilik = float(tahmin.get('olasilik', 50.0))
                            sinyal = tahmin.get('sinyal', 'BEKLE')
                            skorlar.append((olasilik, hisse, son_fiyat, sinyal))
                        except Exception as e:
                            hata_sayisi += 1

                    if not skorlar:
                        self.bot.mesaj_gonder(f"⚠️ Hiçbir hisseden veri/model sonucu alınamadı! (Hata sayısı: {hata_sayisi}). `veri_cekici.py` veya `xgboost_motor.py` kontrol edilmeli.")
                    else:
                        # Olasılığa göre en yüksekten en düşüğe sırala
                        skorlar.sort(reverse=True, key=lambda x: x[0])
                        en_iyiler = skorlar[:8]
                        satirlar = [f"• **{h}**: {f:.2f} ₺ | Sinyal: **{s}** (Olasılık: **%{o:.1f}**)" for o, h, f, s in en_iyiler]
                        rapor = "🏆 **XGBoost En Yüksek Skorlu İlk 8 Hisse:**\n\n" + "\n".join(satirlar)
                        self.bot.mesaj_gonder(rapor)

                # 3. PORTFÖY DURUMU
                elif "portföy" in metin or "portfoy" in metin or "durum" in metin:
                    portfoy = self.hafiza.get("portfoy", [])
                    if not portfoy:
                        self.bot.mesaj_gonder("Portföyün şu an boş görünüyor.")
                    else:
                        mesajlar = []
                        for p in portfoy:
                            df = self.veri_motoru.hisse_verisi_cek(p["hisse"], periyot="1y")
                            if df is not None and not df.empty:
                                son = float(df['Close'].iloc[-1])
                                kar = ((son - p["maliyet"]) / p["maliyet"]) * 100
                                mesajlar.append(f"• **{p['hisse']}**: Maliyet {p['maliyet']} ₺ ➔ Güncel {son:.2f} ₺ (%{kar:+.2f})")
                        self.bot.mesaj_gonder("📊 **Portföy Özeti:**\n" + "\n".join(mesajlar))

                else:
                    self.bot.mesaj_gonder(
                        "Komutunu tam eşleştiremedim. Şunları doğrudan yazabilirsin:\n"
                        "• `RSI 50 ile 60 arası hisseleri tara`\n"
                        "• `EMA 5 üzerinde kapanan hisseleri tara`\n"
                        "• `Hacim 1 milyon üzeri hisseleri tara`\n"
                        "• `Genel tarama yap` (En yüksek XGBoost skorlu hisseleri getirir)\n"
                        "• `Portföy durumu`"
                    )

        except Exception as e:
            print(f"Genel döngü hatası: {e}")

if __name__ == "__main__":
    ajan = BistAkilliTaramaAjan()
    for _ in range(12):
        ajan.mesajlari_isle()
        time.sleep(5)
