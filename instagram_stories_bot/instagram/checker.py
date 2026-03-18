from __future__ import annotations

import re
from dataclasses import dataclass
from typing import List

import httpx

from instagram_stories_bot.config import REQUEST_TIMEOUT
from instagram_stories_bot.instagram.exceptions import (
    AccountNotFoundError,
    InstagramError,
    NoStoriesError,
    PrivateAccountError,
    RateLimitError,
)
from instagram_stories_bot.utils.logger import get_logger

logger = get_logger(__name__)

_USERNAME_RE = re.compile(r"^[A-Za-z0-9._]{1,30}$")


@dataclass
class StoryItem:
    """Элемент сторис."""
    media_url: str
    media_type: str  # "image" или "video"
    taken_at: int


@dataclass
class AccountInfo:
    """Краткая информация об аккаунте."""
    username: str
    full_name: str
    is_private: bool
    profile_pic_url: str


def _validate_username(username: str) -> str:
    """Валидирует и нормализует username."""
    username = username.strip().lstrip("@")
    if not _USERNAME_RE.match(username):
        raise InstagramError(f"Некорректный username: {username}")
    return username


async def get_account_info(username: str) -> AccountInfo:
    """Получает публичную информацию об аккаунте через web-API Instagram."""
    username = _validate_username(username)
    url = f"https://www.instagram.com/api/v1/users/web_profile_info/?username={username}"
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/120.0.0.0 Safari/537.36"
        ),
        "X-IG-App-ID": "936619743392459",
    }

    logger.info("Запрос информации об аккаунте: %s", username)

    async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT, follow_redirects=True) as client:
        try:
            response = await client.get(url, headers=headers)
        except httpx.TimeoutException:
            raise InstagramError("Таймаут при запросе к Instagram")
        except httpx.HTTPError as exc:
            raise InstagramError(f"Ошибка HTTP: {exc}")

    if response.status_code == 404:
        raise AccountNotFoundError(f"Аккаунт @{username} не найден")
    if response.status_code == 429:
        raise RateLimitError("Слишком много запросов. Попробуйте позже.")
    if response.status_code != 200:
        logger.warning("Instagram вернул статус %d для %s", response.status_code, username)
        raise InstagramError(
            f"Instagram вернул код {response.status_code}. Возможно, доступ ограничен."
        )

    try:
        data = response.json()
        user = data["data"]["user"]
    except (KeyError, TypeError, ValueError):
        raise AccountNotFoundError(f"Не удалось получить данные аккаунта @{username}")

    return AccountInfo(
        username=user.get("username", username),
        full_name=user.get("full_name", ""),
        is_private=user.get("is_private", True),
        profile_pic_url=user.get("profile_pic_url_hd", user.get("profile_pic_url", "")),
    )


async def get_stories(username: str) -> List[StoryItem]:
    """
    Получает сторис публичного аккаунта.

    Instagram закрыл публичный API сторис, поэтому данная функция использует
    web endpoint, который может быть ограничен. В случае ограничения сообщаем
    пользователю об альтернативных способах просмотра.
    """
    account = await get_account_info(username)

    if account.is_private:
        raise PrivateAccountError(
            f"Аккаунт @{account.username} является приватным. "
            "Сторис недоступны для просмотра."
        )

    logger.info("Аккаунт @%s публичный, попытка получить сторис...", account.username)

    # Instagram сильно ограничивает доступ к сторис без авторизации.
    # Используем публичный endpoint stories, который может быть недоступен.
    url = f"https://www.instagram.com/api/v1/feed/reels_media/?reel_ids={account.username}"
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/120.0.0.0 Safari/537.36"
        ),
        "X-IG-App-ID": "936619743392459",
    }

    async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT, follow_redirects=True) as client:
        try:
            response = await client.get(url, headers=headers)
        except httpx.TimeoutException:
            raise InstagramError("Таймаут при запросе сторис")
        except httpx.HTTPError as exc:
            raise InstagramError(f"Ошибка HTTP при запросе сторис: {exc}")

    if response.status_code == 429:
        raise RateLimitError("Слишком много запросов. Попробуйте позже.")

    if response.status_code != 200:
        raise NoStoriesError(
            f"Не удалось загрузить сторис @{account.username}. "
            "Instagram ограничивает доступ к сторис без авторизации."
        )

    try:
        data = response.json()
        reels = data.get("reels_media", []) or data.get("reels", {})
    except (ValueError, AttributeError):
        raise NoStoriesError(f"Нет доступных сторис у @{account.username}")

    stories: List[StoryItem] = []

    items_list = []
    if isinstance(reels, list):
        for reel in reels:
            items_list.extend(reel.get("items", []))
    elif isinstance(reels, dict):
        for reel in reels.values():
            items_list.extend(reel.get("items", []))

    for item in items_list:
        media_type = "video" if item.get("video_versions") else "image"
        if media_type == "video":
            versions = item["video_versions"]
            media_url = versions[0]["url"] if versions else ""
        else:
            candidates = item.get("image_versions2", {}).get("candidates", [])
            media_url = candidates[0]["url"] if candidates else ""

        if media_url:
            stories.append(
                StoryItem(
                    media_url=media_url,
                    media_type=media_type,
                    taken_at=item.get("taken_at", 0),
                )
            )

    if not stories:
        raise NoStoriesError(
            f"У @{account.username} сейчас нет активных сторис, "
            "либо Instagram ограничил доступ без авторизации."
        )

    logger.info("Найдено %d сторис у @%s", len(stories), account.username)
    return stories
