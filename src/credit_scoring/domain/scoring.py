from dataclasses import dataclass
from enum import IntEnum

from .money import Money


class Decision(IntEnum):
    APPROVED = 1
    REJECTED = 2


class RejectionReason(IntEnum):
    AGE_OUT_OF_RANGE = 1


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
    return ScoringResult(Decision.APPROVED, ())
