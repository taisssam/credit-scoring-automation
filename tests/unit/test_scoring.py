from dataclasses import replace

import pytest

from credit_scoring.domain import (
    CreditInfo,
    Decision,
    Money,
    RejectionReason,
    ScoreRequest,
    ScoringResult,
    evaluate,
)

pytestmark = pytest.mark.unit


@pytest.fixture
def score_request() -> ScoreRequest:
    return ScoreRequest(user_id=101, age=30, income=Money(30000, 0), amount=Money(120000, 0))


@pytest.fixture
def credit_info() -> CreditInfo:
    return CreditInfo(user_id=101, credit_score=700, has_active_overdue=False)


def test_evaluate_approves_valid_request(
    score_request: ScoreRequest, credit_info: CreditInfo
) -> None:
    result = evaluate(score_request, credit_info)

    assert result == ScoringResult(Decision.APPROVED, ())


@pytest.mark.parametrize(
    ("age", "expected_decision", "expected_reasons"),
    [
        pytest.param(20, Decision.REJECTED, (RejectionReason.AGE_OUT_OF_RANGE,), id="U01-age-20"),
        pytest.param(21, Decision.APPROVED, (), id="U01-age-21"),
        pytest.param(22, Decision.APPROVED, (), id="U01-age-22"),
        pytest.param(64, Decision.APPROVED, (), id="U01-age-64"),
        pytest.param(65, Decision.APPROVED, (), id="U01-age-65"),
        pytest.param(66, Decision.REJECTED, (RejectionReason.AGE_OUT_OF_RANGE,), id="U01-age-66"),
    ],
)
def test_evaluate_applies_inclusive_age_limits(
    score_request: ScoreRequest,
    credit_info: CreditInfo,
    age: int,
    expected_decision: Decision,
    expected_reasons: tuple[RejectionReason, ...],
) -> None:
    request = replace(score_request, age=age)

    result = evaluate(request, credit_info)

    assert result == ScoringResult(expected_decision, expected_reasons)
