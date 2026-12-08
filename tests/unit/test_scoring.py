from dataclasses import replace
from decimal import Decimal, localcontext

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
from credit_scoring.domain.scoring import _loan_limit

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


@pytest.mark.parametrize(
    ("income", "expected"),
    [
        pytest.param(
            Money(29999, 99),
            ScoringResult(Decision.REJECTED, (RejectionReason.INCOME_TOO_LOW,)),
            id="U02-below-income-threshold",
        ),
        pytest.param(Money(30000, 0), ScoringResult(Decision.APPROVED, ()), id="U02-at-threshold"),
        pytest.param(
            Money(30000, 1), ScoringResult(Decision.APPROVED, ()), id="U02-above-threshold"
        ),
    ],
)
def test_evaluate_applies_income_threshold(
    score_request: ScoreRequest, credit_info: CreditInfo, income: Money, expected: ScoringResult
) -> None:
    request = replace(score_request, income=income)

    result = evaluate(request, credit_info)

    assert result == expected


@pytest.mark.parametrize(
    ("amount", "expected"),
    [
        pytest.param(
            Money(0, -1),
            ScoringResult(Decision.REJECTED, (RejectionReason.AMOUNT_NOT_POSITIVE,)),
            id="U03-negative-cent",
        ),
        pytest.param(
            Money(0, 0),
            ScoringResult(Decision.REJECTED, (RejectionReason.AMOUNT_NOT_POSITIVE,)),
            id="U03-zero",
        ),
        pytest.param(Money(0, 1), ScoringResult(Decision.APPROVED, ()), id="U03-positive-cent"),
    ],
)
def test_evaluate_requires_positive_loan_amount(
    score_request: ScoreRequest, credit_info: CreditInfo, amount: Money, expected: ScoringResult
) -> None:
    request = replace(score_request, amount=amount)

    result = evaluate(request, credit_info)

    assert result == expected


@pytest.mark.parametrize(
    ("income", "amount", "exceeds_limit"),
    [
        pytest.param(Money(30000, 0), Money(359999, 99), False, id="U04-income-30k-below-limit"),
        pytest.param(Money(30000, 0), Money(360000, 0), False, id="U04-income-30k-at-limit"),
        pytest.param(Money(30000, 0), Money(360000, 1), True, id="U04-income-30k-above-limit"),
        pytest.param(Money(50000, 0), Money(599999, 99), False, id="U04-income-50k-below-limit"),
        pytest.param(Money(50000, 0), Money(600000, 0), False, id="U04-income-50k-at-limit"),
        pytest.param(Money(50000, 0), Money(600000, 1), True, id="U04-income-50k-above-limit"),
        pytest.param(
            Money(30000, 1), Money(360000, 12), False, id="U04-fractional-income-at-limit"
        ),
        pytest.param(
            Money(30000, 1), Money(360000, 13), True, id="U04-fractional-income-above-limit"
        ),
    ],
)
def test_evaluate_applies_limit_of_twelve_monthly_incomes(
    score_request: ScoreRequest,
    credit_info: CreditInfo,
    income: Money,
    amount: Money,
    exceeds_limit: bool,
) -> None:
    request = replace(score_request, income=income, amount=amount)
    if exceeds_limit:
        expected = ScoringResult(Decision.REJECTED, (RejectionReason.AMOUNT_EXCEEDS_LIMIT,))
    else:
        expected = ScoringResult(Decision.APPROVED, ())

    result = evaluate(request, credit_info)

    assert result == expected


@pytest.mark.parametrize(
    ("income", "expected"),
    [
        pytest.param(Money(30000, 1), "360000.12", id="U12-fractional-income"),
        pytest.param(
            Money(9223372036854775807, 99), "110680464442257309695.88", id="U12-int64-max"
        ),
    ],
)
def test_loan_limit_preserves_hundredths_and_large_values(income: Money, expected: str) -> None:
    with localcontext(prec=5, Emax=9):
        limit = _loan_limit(income.to_decimal())

    assert limit == Decimal(expected)


@pytest.mark.parametrize(
    ("score", "expected"),
    [
        pytest.param(
            599,
            ScoringResult(Decision.REJECTED, (RejectionReason.CREDIT_SCORE_TOO_LOW,)),
            id="U05-below-score-threshold",
        ),
        pytest.param(600, ScoringResult(Decision.APPROVED, ()), id="U05-at-score-threshold"),
        pytest.param(601, ScoringResult(Decision.APPROVED, ()), id="U05-above-score-threshold"),
    ],
)
def test_evaluate_applies_credit_score_threshold(
    score_request: ScoreRequest, credit_info: CreditInfo, score: int, expected: ScoringResult
) -> None:
    info = replace(credit_info, credit_score=score)

    result = evaluate(score_request, info)

    assert result == expected


@pytest.mark.parametrize(
    ("has_active_overdue", "expected"),
    [
        pytest.param(False, ScoringResult(Decision.APPROVED, ()), id="U06-no-overdue"),
        pytest.param(
            True,
            ScoringResult(Decision.REJECTED, (RejectionReason.OVERDUE_DEBT,)),
            id="U06-active-overdue",
        ),
    ],
)
def test_evaluate_rejects_active_overdue(
    score_request: ScoreRequest,
    credit_info: CreditInfo,
    has_active_overdue: bool,
    expected: ScoringResult,
) -> None:
    info = replace(credit_info, has_active_overdue=has_active_overdue)

    result = evaluate(score_request, info)

    assert result == expected


def test_evaluate_collects_all_applicable_reasons_in_rule_order(
    score_request: ScoreRequest, credit_info: CreditInfo
) -> None:
    request = replace(score_request, age=20, income=Money(29999, 99), amount=Money(360000, 1))
    info = replace(credit_info, credit_score=599, has_active_overdue=True)

    result = evaluate(request, info)

    assert result == ScoringResult(
        Decision.REJECTED,
        (
            RejectionReason.AGE_OUT_OF_RANGE,
            RejectionReason.INCOME_TOO_LOW,
            RejectionReason.AMOUNT_EXCEEDS_LIMIT,
            RejectionReason.CREDIT_SCORE_TOO_LOW,
            RejectionReason.OVERDUE_DEBT,
        ),
    )


def test_evaluate_is_independent_of_previous_calls(
    score_request: ScoreRequest, credit_info: CreditInfo
) -> None:
    overdue_info = replace(credit_info, has_active_overdue=True)

    first = evaluate(score_request, credit_info)
    rejected = evaluate(score_request, overdue_info)
    repeated = evaluate(score_request, credit_info)

    assert first == repeated == ScoringResult(Decision.APPROVED, ())
    assert rejected == ScoringResult(Decision.REJECTED, (RejectionReason.OVERDUE_DEBT,))
