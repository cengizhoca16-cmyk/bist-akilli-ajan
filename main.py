# ==========================================
# PROJE ADI: BIST Hibrit Akıllı Ajan
# DOSYA: main.py (Ana Kontrol ve Yönetim Merkezi)
# ==========================================

import os
import time
from datetime import datetime
from src.veri_cekici import VeriCekici
from src.teknik_ajan import TeknikAnalizAjani
from src.telegram_bot import TelegramBot

class BistHibritAjanMaster:
    def __init__(self):
        print("🤖 BIST Hibrit Akıllı Ajan Başlatılıyor...")
        self.portfoy = []  # Örn: [{"hisse": "THYAO", "maliyet": 310.0, "lot": 50}]
        self.veri_motoru = VeriCekici()
        self.teknik_motor = TeknikAnalizAjani()
        
        # Telegram Bot Bilgileri (İleride GitHub Secret olarak gizlenecek)
        TOKEN = os.getenv("TELEGRAM_TOKEN", "BURAYA_TOKEN_GELECEK")
        CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "BURAYA_CHAT_ID_GELECEK")
        self.bot = TelegramBot(TOKEN, CHAT_ID)

    def portfoye_ekle(self, hisse: str, fiyat: float, lot: int):
        """Kullanıcının 'Hisse aldım' komutunu işler ve portföye kaydeder."""
        hisse_kodu = hisse.upper()
        self.portfoy.append({
            "hisse": hisse_kodu,
            "maliyet": fiyat,
            "lot": lot,
            "tarih": datetime.now().strftime("%Y-%m-%d %H:%M")
        })
        mesaj = f"✅ Portföye Eklendi: **{hisse_kodu}** | Maliyet: {fiyat} ₺ | Adet: {lot} Lot. Saatlik takip başlatıldı."
        print(mesaj)
        self.bot.mesaj_gonder(mesaj)
        return mesaj

    def portfoyden_cikar(self, hisse: str, satis_fiyati: float):
        """Satış gerçekleştiğinde kâr/zarar hesaplar."""
        hisse_kodu = hisse.upper()
        for item in self.portfoy:
            if item["hisse"] == hisse_kodu:
                maliyet = item["maliyet"]
                adet = item["lot"]
                kar_zarar_tl = (satis_fiyati - maliyet) * adet
                kar_zarar_yuzde = ((satis_fiyati - maliyet) / maliyet) * 100
                self.portfoy.remove(item)
                mesaj = f"💰 Satış Gerçekleşti: {hisse_kodu}\nKâr/Zarar: %{kar_zarar_yuzde:.2f} ({kar_zarar_tl:+.2f} ₺). Hafızaya işlendi."
                print(mesaj)
                self.bot.mesaj_gonder(mesaj)
                return mesaj
        return f"⚠️ {hisse_kodu} portföyünüzde bulunamadı."

    def seans_ici_saatlik_kontrol(self):
        """Borsa açıkken (10:05 - 18:05 arası her saat başı) portföyü tarar."""
        simdi = datetime.now().strftime("%H:%M")
        print(f"[{simdi}] Seans İçi Saatlik Kontrol: {len(self.portfoy)} hisse taranıyor...")
        
        for p in self.portfoy:
            hisse = p["hisse"]
            df = self.veri_motoru.hisse_verisi_cek(hisse, periyot="1mo")
            if not df.empty:
                df_ teknik = self.teknik_motor.gostergeleri_hesapla(df)
                son_fiyat = float(df_teknik['Close'].iloc[-1])
                rsi = float(df_teknik['RSI'].iloc[-1])
                
                # Örnek Seans İçi Kontrol (RSI aşırı satım/alım veya fiyat uyarısı)
                if rsi > 80:
                    self.bot.mesaj_gonder(f"⚠️ UYARI! {hisse} aşırı alım bölgesinde (RSI: {rsi:.1f}). Fiyat: {son_fiyat:.2f} ₺")
                elif rsi < 20:
                    self.bot.mesaj_gonder(f"💡 BİLGİ: {hisse} aşırı satım bölgesinde (RSI: {rsi:.1f}). Fiyat: {son_fiyat:.2f} ₺")

    def gunluk_rapor_olustur(self):
        """Her gün saat 19:00'da çalışacak günlük özet raporu."""
        rapor = "📊 **BIST Günlük Tarama ve Ajan Raporu**\nSistem aktif ve çalışıyor."
        self.bot.mesaj_gonder(rapor)

if __name__ == "__main__":
    ajan = BistHibritAjanMaster()
    print("Ajan başarıyla başlatıldı ve modüller bağlandı.")
