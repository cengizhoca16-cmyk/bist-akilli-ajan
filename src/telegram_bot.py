# ==========================================
# PROJE ADI: BIST Hibrit Akıllı Ajan
# DOSYA: src/telegram_bot.py
# ==========================================

import requests

class TelegramBot:
    def __init__(self, token: str, chat_id: str):
        self.token = token
        self.chat_id = chat_id
        self.api_url = f"https://api.telegram.org/bot{self.token}"

    def mesaj_gonder(self, metin: str):
        """
        Telegram üzerinden kullanıcıya mesaj veya rapor gönderir.
        """
        url = f"{self.api_url}/sendMessage"
        payload = {
            "chat_id": self.chat_id,
            "text": metin,
            "parse_mode": "Markdown"
        }
        try:
            response = requests.post(url, json=payload)
            if response.status_code != 200:
                print(f"❌ Telegram mesajı gönderilemedi: {response.text}")
        except Exception as e:
            print(f"❌ Telegram bağlantı hatası: {e}")
