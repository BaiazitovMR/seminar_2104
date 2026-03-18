from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, filters

from instagram_stories_bot.bot.handlers import (
    check_handler,
    help_handler,
    message_handler,
    start_handler,
)
from instagram_stories_bot.config import TELEGRAM_BOT_TOKEN
from instagram_stories_bot.utils.logger import get_logger

logger = get_logger(__name__)


def create_app():
    """Создаёт и настраивает Telegram-приложение."""
    if not TELEGRAM_BOT_TOKEN:
        raise ValueError(
            "TELEGRAM_BOT_TOKEN не задан. "
            "Укажите его в файле .env или переменных окружения."
        )

    application = ApplicationBuilder().token(TELEGRAM_BOT_TOKEN).build()

    application.add_handler(CommandHandler("start", start_handler))
    application.add_handler(CommandHandler("help", help_handler))
    application.add_handler(CommandHandler("check", check_handler))
    application.add_handler(
        MessageHandler(filters.TEXT & ~filters.COMMAND, message_handler)
    )

    logger.info("Бот настроен и готов к запуску")
    return application


def run() -> None:
    """Запускает бота в режиме polling."""
    app = create_app()
    logger.info("Запуск бота...")
    app.run_polling()
