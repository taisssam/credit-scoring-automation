from collections.abc import Iterator
from contextlib import closing

import pytest

from credit_scoring.adapters.credit_score import CreditScoreClient
from credit_scoring.domain import CreditInfo
from credit_scoring.generated import credit_scoring_pb2 as pb
from tests.support.credit_score_stub import CreditScoreStub, serve_credit_score_stub

pytestmark = pytest.mark.contract


@pytest.fixture
def credit_score() -> Iterator[tuple[CreditScoreClient, CreditScoreStub]]:
    with serve_credit_score_stub() as (target, stub), closing(CreditScoreClient(target)) as client:
        assert stub.requests == ()
        yield client, stub


def test_sends_user_id_and_returns_exact_credit_info(
    credit_score: tuple[CreditScoreClient, CreditScoreStub],
) -> None:
    client, stub = credit_score
    stub.reply(101, pb.GetUserInfoResponse(user_id=101, credit_score=599, has_active_overdue=False))

    info = client.get_user_info(101)

    assert stub.requests == (101,)
    assert info == CreditInfo(user_id=101, credit_score=599, has_active_overdue=False)
