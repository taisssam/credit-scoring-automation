"""Общие прикладные ошибки, не зависящие от транспорта."""


class CreditServiceError(Exception):
    """Ошибка получения кредитной информации."""


class CreditServiceProtocolError(CreditServiceError):
    """Ответ внешнего сервиса нарушает контракт."""
