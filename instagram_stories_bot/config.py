import os

from dotenv import load_dotenv

load_dotenv()

TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")

# Таймаут для HTTP-запросов к Instagram (в секундах)
REQUEST_TIMEOUT = int(os.getenv("REQUEST_TIMEOUT", "10"))
