#!/usr/bin/env python3
"""
🎯 FREELANCE HUNTER v2 — Максимальна автоматизація
====================================================
Бот сам знаходить замовлення, сам виконує, тобі залишається
тільки скопіювати відповідь і скинути файл клієнту.

ВСТАНОВЛЕННЯ:
  pip install -r requirements.txt

ЗАПУСК ЛОКАЛЬНО:
  Заповни змінні нижче і запусти: python bot.py

ДЕПЛОЙ НА RAILWAY:
  Дивись README.md
"""
import os
import logging
from core.bot import HunterBot

logging.basicConfig(
    format="%(asctime)s [%(levelname)s] %(name)s — %(message)s",
    level=logging.INFO,
    datefmt="%H:%M:%S",
)

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  🔑 ТВОЇ КЛЮЧІ (або через Railway Variables — рекомендовано)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "ВСТАВ_TOKEN_ТУТ")
ANTHROPIC_API_KEY  = os.environ.get("ANTHROPIC_API_KEY",  "ВСТАВ_API_KEY_ТУТ")
ALLOWED_USER_ID    = int(os.environ.get("ALLOWED_USER_ID", "0"))

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

if __name__ == "__main__":
    if "ВСТАВ" in TELEGRAM_BOT_TOKEN:
        print("\n❌ Встав свої ключі в bot.py або в Railway Variables!\n")
        exit(1)

    bot = HunterBot(
        token=TELEGRAM_BOT_TOKEN,
        api_key=ANTHROPIC_API_KEY,
        user_id=ALLOWED_USER_ID,
    )
    bot.run()
