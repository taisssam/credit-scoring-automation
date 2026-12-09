"""Прикладной сценарий и порты кредитного скоринга."""

from typing import Protocol

from credit_scoring.domain import (
    CreditInfo,
    EvaluationSnapshot,
    ScoreRequest,
    ScoringResult,
    evaluate,
)

__all__ = ["CreditInfoProvider", "EvaluationRepository", "ScoreApplication"]


class CreditInfoProvider(Protocol):
    def get_user_info(self, user_id: int) -> CreditInfo: ...


class EvaluationRepository(Protocol):
    def save(self, snapshot: EvaluationSnapshot) -> None: ...


class ScoreApplication:
    def __init__(self, provider: CreditInfoProvider, repository: EvaluationRepository) -> None:
        self._provider = provider
        self._repository = repository

    def score(self, request: ScoreRequest) -> ScoringResult:
        credit_info = self._provider.get_user_info(request.user_id)
        result = evaluate(request, credit_info)
        self._repository.save(EvaluationSnapshot(request, credit_info, result))
        return result
