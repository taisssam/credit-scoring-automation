from unittest.mock import Mock

import pytest

from credit_scoring.application import CreditInfoProvider, EvaluationRepository, ScoreApplication
from credit_scoring.domain import (
    CreditInfo,
    Decision,
    EvaluationSnapshot,
    Money,
    ScoreRequest,
    ScoringResult,
)

pytestmark = pytest.mark.unit


def test_score_saves_evaluation_snapshot_and_returns_result() -> None:
    request = ScoreRequest(user_id=101, age=30, income=Money(30_000, 1), amount=Money(120_000, 1))
    credit_info = CreditInfo(user_id=101, credit_score=700, has_active_overdue=False)
    expected = ScoringResult(decision=Decision.APPROVED, reasons=())
    provider = Mock(spec=CreditInfoProvider)
    provider.get_user_info.return_value = credit_info
    repository = Mock(spec=EvaluationRepository)
    application = ScoreApplication(provider, repository)

    result = application.score(request)

    provider.get_user_info.assert_called_once_with(101)
    repository.save.assert_called_once_with(EvaluationSnapshot(request, credit_info, expected))
    assert result == expected
