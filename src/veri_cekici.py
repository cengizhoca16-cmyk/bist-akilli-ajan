# ==========================================
# PROJE ADI: BIST Hibrit Akıllı Ajan
# DOSYA: src/veri_cekici.py
# ==========================================

import yfinance as yf
import pandas as pd

class VeriCekici:
    def __init__(self):
        print("📥 Veri Çekici Modülü yüklendi.")

    def hisse_verisi_cek(self, hisse_kodu: str, periyot: str = "6mo") -> pd.DataFrame:
        """
        BIST hisseleri için Yahoo Finance üzerinden OHLCV verisi çeker.
        (BIST hisseleri için otomatik olarak sonuna '.IS' ekler, örn: THYAO.IS)
        """
        sembol = f"{hisse_kodu.upper()}.IS"
        try:
            veri = yf.download(sembol, period=periyot, interval="1d", progress=False)
            if veri.empty:
                print(f"⚠️ Uyarı: {sembol} için veri bulunamadı!")
            return veri
        except Exception as e:
            print(f"❌ Veri çekme hatası ({sembol}): {e}")
            return pd.DataFrame()

    def bist100_verisi_cek(self, periyot: str = "6mo") -> pd.DataFrame:
        """
        BIST 100 endeks verisini (XU100.IS) çeker.
        """
        return self.hisse_verisi_cek("XU100", periyot=periyot)
