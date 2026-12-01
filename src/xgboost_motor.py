# ==========================================
# PROJE ADI: BIST Hibrit Akıllı Ajan
# DOSYA: src/xgboost_motor.py
# ==========================================

import pandas as pd
import numpy as np
import xgboost as xgb

class XGBoostTahminMotoru:
    def __init__(self):
        print("🧠 XGBoost Tahmin Motoru yüklendi.")

    def model_egit_ve_tahmin_et(self, df: pd.DataFrame) -> dict:
        """
        Geçmiş fiyat, hacim ve teknik göstergeleri kullanarak 
        önümüzdeki 5 işlem günü için yükseliş olasılığı (Al/Sat/Bekle) üretir.
        """
        if df.empty or len(df) < 60:
            return {"sinyal": "BEKLE", "olasilik": 0.0, "mesaj": "Yetersiz veri"}

        # Öznitelik (Feature) türetme
        df['Getiri'] = df['Close'].pct_change()
        df['Target'] = np.where(df['Close'].shift(-5) > df['Close'], 1, 0) # 5 gün sonraki yön

        features = ['RSI', 'MACD', 'EMA_20', 'EMA_50', 'Volume_SMA_20', 'Trend_Açısı']
        
        # Eksik verileri temizle
        egitim_df = df.dropna(subset=features + ['Target'])
        
        if len(egitim_df) < 30:
            return {"sinyal": "BEKLE", "olasilik": 0.0, "mesaj": "Eğitim verisi az"}

        X = egitim_df[features]
        y = egitim_df['Target']

        # XGBoost Sınıflandırıcı Modelini Kur ve Eğit
        model = xgb.XGBClassifier(n_estimators=50, max_depth=3, learning_rate=0.1, random_state=42)
        model.fit(X, y)

        # En son günün verisiyle tahmin yap
        son_veri = X.iloc[[-1]]
        olasilik = float(model.predict_proba(son_veri)[0][1]) # Yükseliş olasılığı (0 ile 1 arası)

        # Karar mekanizması
        if olasilik >= 0.65:
            sinyal = "AL"
        elif olasilik <= 0.35:
            sinyal = "SAT"
        else:
            sinyal = "BEKLE"

        return {
            "sinyal": sinyal,
            "olasilik": round(olasilik * 100, 2),
            "mesaj": f"XGBoost 5 günlük yükseliş olasılığı: %{olasilik * 100:.1f}"
        }
