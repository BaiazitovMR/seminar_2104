class InstagramError(Exception):
    """Базовое исключение для ошибок Instagram."""


class AccountNotFoundError(InstagramError):
    """Аккаунт не найден."""


class PrivateAccountError(InstagramError):
    """Аккаунт является приватным."""


class NoStoriesError(InstagramError):
    """У аккаунта нет доступных сторис."""


class RateLimitError(InstagramError):
    """Слишком много запросов к Instagram."""
