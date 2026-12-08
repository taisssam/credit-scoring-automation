"""Общие прикладные ошибки, не зависящие от транспорта."""


class CreditServiceError(Exception):
    """Ошибка получения кредитной информации."""


class CreditServiceProtocolError(CreditServiceError):
    """Ответ внешнего сервиса нарушает контракт."""


class CreditServiceDeadlineExceeded(CreditServiceError):
    """Истёк срок ожидания ответа внешнего сервиса."""


class CreditServiceUnavailable(CreditServiceError):
    """Внешний сервис недоступен."""


class StorageError(Exception):
    """Не удалось сохранить результат оценки."""
