from telegram import Update
from telegram.ext import ContextTypes

from instagram_stories_bot.instagram.checker import get_account_info, get_stories
from instagram_stories_bot.instagram.exceptions import (
    AccountNotFoundError,
    InstagramError,
    NoStoriesError,
    PrivateAccountError,
    RateLimitError,
)
from instagram_stories_bot.utils.logger import get_logger

logger = get_logger(__name__)


async def start_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Обработчик команды /start."""
    await update.message.reply_text(
        "Привет! Я бот для проверки Instagram сторис.\n\n"
        "Отправь мне username Instagram-аккаунта (например: natgeo), "
        "и я попробую найти его сторис.\n\n"
        "Команды:\n"
        "/start — начало работы\n"
        "/help — справка\n"
        "/check <username> — проверить сторис"
    )


async def help_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Обработчик команды /help."""
    await update.message.reply_text(
        "Как пользоваться ботом:\n\n"
        "1. Отправь username (например: natgeo или @natgeo)\n"
        "2. Или используй команду /check natgeo\n\n"
        "Бот проверит, является ли аккаунт публичным, "
        "и попытается получить доступные сторис.\n\n"
        "Ограничения:\n"
        "— Работает только с публичными аккаунтами\n"
        "— Instagram может ограничивать доступ к сторис без авторизации"
    )


async def check_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Обработчик команды /check <username>."""
    if not context.args:
        await update.message.reply_text("Использование: /check <username>")
        return
    username = context.args[0]
    await _process_username(update, username)


async def message_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Обработчик текстовых сообщений (username напрямую)."""
    username = update.message.text.strip()
    if not username:
        return
    await _process_username(update, username)


async def _process_username(update: Update, username: str) -> None:
    """Общая логика обработки username."""
    username = username.lstrip("@")
    logger.info(
        "Пользователь %s запросил сторис для @%s",
        update.effective_user.id,
        username,
    )

    await update.message.reply_text(f"Проверяю аккаунт @{username}...")

    # Шаг 1 — получить информацию об аккаунте
    try:
        account = await get_account_info(username)
    except AccountNotFoundError:
        await update.message.reply_text(f"Аккаунт @{username} не найден.")
        return
    except RateLimitError:
        await update.message.reply_text(
            "Слишком много запросов к Instagram. Попробуйте через пару минут."
        )
        return
    except InstagramError as exc:
        logger.error("Ошибка при проверке аккаунта @%s: %s", username, exc)
        await update.message.reply_text(f"Ошибка: {exc}")
        return

    # Шаг 2 — проверить приватность
    if account.is_private:
        await update.message.reply_text(
            f"Аккаунт @{account.username} ({account.full_name}) является приватным.\n"
            "Сторис недоступны для просмотра."
        )
        return

    await update.message.reply_text(
        f"Аккаунт @{account.username} ({account.full_name}) — публичный.\n"
        "Ищу сторис..."
    )

    # Шаг 3 — получить сторис
    try:
        stories = await get_stories(username)
    except (PrivateAccountError, NoStoriesError) as exc:
        await update.message.reply_text(str(exc))
        return
    except RateLimitError:
        await update.message.reply_text(
            "Слишком много запросов к Instagram. Попробуйте через пару минут."
        )
        return
    except InstagramError as exc:
        logger.error("Ошибка при получении сторис @%s: %s", username, exc)
        await update.message.reply_text(f"Ошибка при получении сторис: {exc}")
        return

    # Шаг 4 — отправить результаты
    await update.message.reply_text(
        f"Найдено сторис: {len(stories)}\nОтправляю медиа..."
    )

    for i, story in enumerate(stories, start=1):
        try:
            if story.media_type == "video":
                await update.message.reply_video(
                    video=story.media_url,
                    caption=f"Сторис {i}/{len(stories)}",
                )
            else:
                await update.message.reply_photo(
                    photo=story.media_url,
                    caption=f"Сторис {i}/{len(stories)}",
                )
        except Exception as exc:
            logger.warning("Не удалось отправить сторис %d: %s", i, exc)
            await update.message.reply_text(
                f"Сторис {i}/{len(stories)} — не удалось отправить медиа.\n"
                f"Ссылка: {story.media_url}"
            )

    await update.message.reply_text("Готово!")
