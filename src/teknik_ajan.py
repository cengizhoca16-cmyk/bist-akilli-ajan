# ==========================================
# PROJE ADI: BIST Hibrit Akıllı Ajan
# DOSYA: src/teknik_ajan.py
# ==========================================

import pandas as pd
import numpy as np

class TeknikAnalizAjani:
    def __init__(self):
        print("📈 Teknik Analiz Ajanı yüklendi.")

    def gostergeleri_hesapla(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Verilen OHLCV DataFrame'i üzerinde istenen teknik göstergeleri hesaplar:
        - RSI (14)
        - MACD
        - EMA 20 / EMA 50
        - Bollinger Bantları
        - 20 Günlük Ortalama Hacim
        - Trend Açısı
        """
        # 1. EMA 20 ve EMA 50
        df['EMA_20'] = df['Close'].ewm(span=20, adjust=False).mean()
        df['EMA_50'] = df['Close'].ewm(span=50, adjust=False).mean()

        # 2. RSI (14)
        delta = df['Close'].diff()
        gain = (delta.where(delta > 0, 0)).rolling(window=14).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=14).mean()
        rs = gain / loss
        df['RSI'] = 100 - (100 / (1 + rs))

        # 3. MACD (12, 26, 9)
        exp1 = df['Close'].ewm(span=12, adjust=False).mean()
        exp2 = df['Close'].ewm(span=26, adjust=False).mean()
        df['MACD'] = exp1 - exp2
        df['MACD_Signal'] = df['MACD'].ewm(span=9, adjust=False).mean()

        # 4. Bollinger Bantları (20, 2)
        df['BB_Middle'] = df['Close'].rolling(window=20).mean()
        std = df['Close'].rolling(window=20).std()
        df['BB_Upper'] = df['BB_Middle'] + (std * 2)
        df['BB_Lower'] = df['BB_Middle'] - (std * 2)

        # 5. 20 Günlük Ortalama Hacim
        df['Volume_SMA_20'] = df['Volume'].rolling(window=20).mean()

        # 6. Trend Açısı (Son 5 günlük değişim açısı)
        df['Trend_Açısı'] = np.arctan(df['Close'].diff(5) / 5) * (180 / np.pi)

        return df

    def mum_formasyonlarini_tara(self, df: pd.DataFrame) -> dict:
        """
        Çekiç, Doji, Boğa Yutan ve Uzun Fitilli Mum formasyonlarını tarar.
        """
        if len(df) < 2:
            return {}
            
        son_mum = df.iloc[-1]
        onceki_mum = df.iloc[-2]
        
        body = abs(son_mum['Close'] - son_mum['Open'])
        top_shadow = son_mum['High'] - max(son_mum['Open'], son_mum['Close'])
        bottom_shadow = min(son_mum['Open'], son_mum['Close']) - son_mum['Low']
        total_range = son_mum['High'] - son_mum['Low']

        formasyonlar = {
            "Doji": body <= (total_range * 0.1) if total_range > 0 else False,
            "Çekiç": (bottom_shadow >= 2 * body) and (top_shadow <= body * 0.2) and (total_range > 0),
            "Uzun_Fitil": (top_shadow > 2 * body) or (bottom_shadow > 2 * body),
            "Boga_Yutan": (onceki_mum['Close'] < onceki_mum['Open']) and (son_mum['Close'] > son_mum['Open']) and (son_mum['Close'] >= onceki_mum['Open']) and (son_mum['Open'] <= onceki_mum['Close'])
        }
        
        return formasyonlar

    def bist100_karsilastir(self, hisse_df: pd.DataFrame, xu100_df: pd.DataFrame) -> dict:
        """
        BIST 100 endeksi ile hisseyi karşılaştırarak Beta ve Korelasyon hesaplar.
        """
        hisse_getiri = hisse_df['Close'].pct_change().dropna()
        xu100_getiri = xu100_df['Close'].pct_change().dropna()
        
        ortak = pd.concat([hisse_getiri, xu100_getiri], axis=1).dropna()
        ortak.columns = ['Hisse', 'XU100']
        
        kovaryans = ortak.cov().iloc[0, 1]
        varyans_xu100 = ortak['XU100'].var()
        beta = kovaryans / varyans_xu100 if varyans_xu100 != 0 else 1.0
        korelasyon = ortak['Hisse'].corr(ortak['XU100'])
        
        return {
            "Beta": round(beta, 2),
            "Korelasyon": round(korelasyon, 2)
        }
