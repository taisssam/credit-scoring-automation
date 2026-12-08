from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from time import monotonic

import grpc
import pytest

from credit_scoring.adapters.credit_score import CreditScoreClient
from credit_scoring.application.errors import (
    CreditServiceDeadlineExceeded,
    CreditServiceError,
    CreditServiceProtocolError,
    CreditServiceUnavailable,
)
from credit_scoring.domain import CreditInfo
from credit_scoring.generated import credit_scoring_pb2 as pb
from tests.support.credit_score_stub import CreditScoreStub, serve_credit_score_stub

pytestmark = pytest.mark.contract


@pytest.fixture
def credit_score() -> Iterator[tuple[CreditScoreClient, CreditScoreStub]]:
    with serve_credit_score_stub() as (target, stub), closing(CreditScoreClient(target)) as client:
        assert stub.requests == ()
        yield client, stub


@pytest.mark.parametrize(
    ("user_id", "rating"),
    [
        pytest.param(101, 599, id="C01-below-threshold"),
        pytest.param(202, 601, id="C01-above-threshold"),
    ],
)
def test_sends_user_id_and_returns_exact_credit_info(
    credit_score: tuple[CreditScoreClient, CreditScoreStub],
    user_id: int,
    rating: int,
) -> None:
    client, stub = credit_score
    stub.reply(
        user_id,
        pb.GetUserInfoResponse(user_id=user_id, credit_score=rating, has_active_overdue=False),
    )

    info = client.get_user_info(user_id)

    assert stub.requests == (user_id,)
    assert info == CreditInfo(user_id=user_id, credit_score=rating, has_active_overdue=False)


@pytest.mark.parametrize(
    "overdue",
    [pytest.param(False, id="C02-no-overdue"), pytest.param(True, id="C02-active-overdue")],
)
def test_preserves_overdue_value(
    credit_score: tuple[CreditScoreClient, CreditScoreStub], overdue: bool
) -> None:
    client, stub = credit_score
    response = pb.GetUserInfoResponse(user_id=101, credit_score=700, has_active_overdue=overdue)
    assert response.HasField("has_active_overdue")
    stub.reply(101, response)

    info = client.get_user_info(101)

    assert info.has_active_overdue is overdue


@pytest.mark.parametrize(
    "field",
    [
        pytest.param("user_id", id="C03-missing-user-id"),
        pytest.param("credit_score", id="C03-missing-rating"),
        pytest.param("has_active_overdue", id="C03-missing-overdue"),
    ],
)
def test_rejects_missing_external_field(
    credit_score: tuple[CreditScoreClient, CreditScoreStub], field: str
) -> None:
    client, stub = credit_score
    response = pb.GetUserInfoResponse(user_id=101, credit_score=700, has_active_overdue=False)
    response.ClearField(field)
    stub.reply(101, response)

    with pytest.raises(CreditServiceProtocolError):
        client.get_user_info(101)

    assert stub.requests == (101,)


def test_rejects_response_for_another_user(
    credit_score: tuple[CreditScoreClient, CreditScoreStub],
) -> None:
    client, stub = credit_score
    stub.reply(101, pb.GetUserInfoResponse(user_id=202, credit_score=700, has_active_overdue=False))

    with pytest.raises(CreditServiceProtocolError):
        client.get_user_info(101)

    assert stub.requests == (101,)


def test_reports_real_deadline_without_retry(
    credit_score: tuple[CreditScoreClient, CreditScoreStub],
) -> None:
    client, stub = credit_score
    gate = stub.reply(
        101,
        pb.GetUserInfoResponse(user_id=101, credit_score=700, has_active_overdue=False),
        hold=True,
    )
    assert gate is not None

    with ThreadPoolExecutor(max_workers=1) as executor:
        started = monotonic()
        call = executor.submit(client.get_user_info, 101)
        try:
            assert stub.wait_for_requests(1, timeout=1.5)
            with pytest.raises(CreditServiceDeadlineExceeded):
                call.result(timeout=4)
            elapsed = monotonic() - started
            assert elapsed == pytest.approx(2, abs=0.6)
            assert stub.requests == (101,)
        finally:
            gate.set()


@pytest.mark.parametrize(
    ("status", "expected_error"),
    [
        pytest.param(grpc.StatusCode.UNAVAILABLE, CreditServiceUnavailable, id="C05-unavailable"),
        pytest.param(grpc.StatusCode.INTERNAL, CreditServiceError, id="C05-other-rpc-error"),
    ],
)
def test_reports_remote_status_without_retry(
    credit_score: tuple[CreditScoreClient, CreditScoreStub],
    status: grpc.StatusCode,
    expected_error: type[CreditServiceError],
) -> None:
    client, stub = credit_score
    stub.fail(101, status)

    with pytest.raises(expected_error) as caught:
        client.get_user_info(101)

    assert type(caught.value) is expected_error
    assert stub.requests == (101,)
