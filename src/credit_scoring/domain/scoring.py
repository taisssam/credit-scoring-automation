from dataclasses import dataclass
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


def evaluate(request: ScoreRequest, credit_info: CreditInfo) -> ScoringResult:
    reasons: list[RejectionReason] = []
    if not 21 <= request.age <= 65:
        reasons.append(RejectionReason.AGE_OUT_OF_RANGE)

    decision = Decision.REJECTED if reasons else Decision.APPROVED
    return ScoringResult(decision, tuple(reasons))
