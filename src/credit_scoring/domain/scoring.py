from dataclasses import dataclass
from decimal import Context, Decimal, localcontext
from enum import IntEnum

from .money import Money


class Decision(IntEnum):
    APPROVED = 1
    REJECTED = 2


class RejectionReason(IntEnum):
    AGE_OUT_OF_RANGE = 1
    INCOME_TOO_LOW = 2
    AMOUNT_NOT_POSITIVE = 3
    AMOUNT_EXCEEDS_LIMIT = 4
    CREDIT_SCORE_TOO_LOW = 5
    OVERDUE_DEBT = 6


@dataclass(frozen=True)
class ScoreRequest:
    user_id: int
    age: int
    income: Money
    amount: Money


@dataclass(frozen=True)
class CreditInfo:
    user_id: int
    credit_score: int
    has_active_overdue: bool


@dataclass(frozen=True)
class ScoringResult:
    decision: Decision
    reasons: tuple[RejectionReason, ...]


@dataclass(frozen=True)
class EvaluationSnapshot:
    """Данные, которые нужны для сохранения одной оценки."""

    request: ScoreRequest
    credit_info: CreditInfo
    result: ScoringResult


def _loan_limit(income: Decimal) -> Decimal:
    with localcontext(Context(prec=40)):
        return income * 12


def evaluate(request: ScoreRequest, credit_info: CreditInfo) -> ScoringResult:
    """Оценить заявку и собрать причины отказа в порядке правил R1–R6."""
    income = request.income.to_decimal()
    amount = request.amount.to_decimal()
    reasons: list[RejectionReason] = []
    if not 21 <= request.age <= 65:
        reasons.append(RejectionReason.AGE_OUT_OF_RANGE)
    if income < 30_000:
        reasons.append(RejectionReason.INCOME_TOO_LOW)
    if amount <= 0:
        reasons.append(RejectionReason.AMOUNT_NOT_POSITIVE)
    if amount > _loan_limit(income):
        reasons.append(RejectionReason.AMOUNT_EXCEEDS_LIMIT)
    if credit_info.credit_score < 600:
        reasons.append(RejectionReason.CREDIT_SCORE_TOO_LOW)
    if credit_info.has_active_overdue:
        reasons.append(RejectionReason.OVERDUE_DEBT)

    decision = Decision.REJECTED if reasons else Decision.APPROVED
    return ScoringResult(decision, tuple(reasons))
