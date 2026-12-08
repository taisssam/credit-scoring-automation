from collections.abc import Iterator
from threading import Event
from unittest.mock import Mock

import grpc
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
from credit_scoring.generated import credit_scoring_pb2 as pb
from credit_scoring.generated import credit_scoring_pb2_grpc as rpc
from credit_scoring.transport import create_server

pytestmark = pytest.mark.api
_TIMEOUT = 5


@pytest.fixture
def request_message() -> pb.ScoreUserRequest:
    return pb.ScoreUserRequest(
        user_id=101,
        age=30,
        income=pb.Money(rubles=30_000),
        amount=pb.Money(rubles=120_000),
    )


@pytest.fixture
def dependencies() -> tuple[Mock, Mock]:
    provider = Mock(spec=CreditInfoProvider)
    provider.get_user_info.return_value = CreditInfo(101, 700, False)
    return provider, Mock(spec=EvaluationRepository)


@pytest.fixture
def client(dependencies: tuple[Mock, Mock]) -> Iterator[rpc.CreditScoringServiceStub]:
    server, port = create_server(ScoreApplication(*dependencies), "127.0.0.1:0")
    server.start()
    try:
        with grpc.insecure_channel(f"127.0.0.1:{port}") as channel:
            grpc.channel_ready_future(channel).result(timeout=_TIMEOUT)
            yield rpc.CreditScoringServiceStub(channel)
    finally:
        assert server.stop(grace=None).wait(_TIMEOUT)


def test_score_user_approves_and_saves_exact_snapshot(
    client: rpc.CreditScoringServiceStub,
    dependencies: tuple[Mock, Mock],
    request_message: pb.ScoreUserRequest,
) -> None:
    request_message.income.hundredths = 1
    request_message.amount.hundredths = 1

    response, call = client.ScoreUser.with_call(request_message, timeout=_TIMEOUT)

    provider, repository = dependencies
    expected_snapshot = EvaluationSnapshot(
        ScoreRequest(101, 30, Money(30_000, 1), Money(120_000, 1)),
        CreditInfo(101, 700, False),
        ScoringResult(Decision.APPROVED, ()),
    )
    assert call.code() == grpc.StatusCode.OK
    assert response == pb.ScoreUserResponse(decision=pb.DECISION_APPROVED, reasons=[])
    provider.get_user_info.assert_called_once_with(101)
    repository.save.assert_called_once_with(expected_snapshot)


def test_score_user_waits_for_save(
    client: rpc.CreditScoringServiceStub,
    dependencies: tuple[Mock, Mock],
    request_message: pb.ScoreUserRequest,
) -> None:
    provider, repository = dependencies
    request_message.income.hundredths = 1
    request_message.amount.hundredths = 1
    save_entered = Event()
    release_save = Event()

    def wait_for_release(snapshot: EvaluationSnapshot) -> None:
        save_entered.set()
        if not release_save.wait(_TIMEOUT):
            raise TimeoutError("Тест не разрешил завершить сохранение")

    repository.save.side_effect = wait_for_release
    call = client.ScoreUser.future(request_message, timeout=2 * _TIMEOUT)
    try:
        assert save_entered.wait(_TIMEOUT)
        provider.get_user_info.assert_called_once_with(101)
        repository.save.assert_called_once_with(
            EvaluationSnapshot(
                ScoreRequest(101, 30, Money(30_000, 1), Money(120_000, 1)),
                CreditInfo(101, 700, False),
                ScoringResult(Decision.APPROVED, ()),
            )
        )
        with pytest.raises(grpc.FutureTimeoutError):
            call.result(timeout=0.1)
    finally:
        release_save.set()

    assert call.result(timeout=_TIMEOUT) == pb.ScoreUserResponse(decision=pb.DECISION_APPROVED)
    assert call.code() == grpc.StatusCode.OK


def test_score_user_returns_every_rejection_reason_in_order(
    client: rpc.CreditScoringServiceStub,
    dependencies: tuple[Mock, Mock],
    request_message: pb.ScoreUserRequest,
) -> None:
    provider, _ = dependencies
    provider.get_user_info.return_value = CreditInfo(101, 599, True)
    request_message.age = 20
    request_message.income.CopyFrom(pb.Money(rubles=29_999, hundredths=99))
    request_message.amount.CopyFrom(pb.Money(rubles=360_000, hundredths=1))

    response, call = client.ScoreUser.with_call(request_message, timeout=_TIMEOUT)

    assert call.code() == grpc.StatusCode.OK
    assert response == pb.ScoreUserResponse(
        decision=pb.DECISION_REJECTED,
        reasons=[
            pb.AGE_OUT_OF_RANGE,
            pb.INCOME_TOO_LOW,
            pb.AMOUNT_EXCEEDS_LIMIT,
            pb.CREDIT_SCORE_TOO_LOW,
            pb.OVERDUE_DEBT,
        ],
    )


def test_score_user_handles_repeated_requests(
    client: rpc.CreditScoringServiceStub,
    dependencies: tuple[Mock, Mock],
    request_message: pb.ScoreUserRequest,
) -> None:
    first, first_call = client.ScoreUser.with_call(request_message, timeout=_TIMEOUT)
    second, second_call = client.ScoreUser.with_call(request_message, timeout=_TIMEOUT)

    _, repository = dependencies
    assert first_call.code() == second_call.code() == grpc.StatusCode.OK
    assert first == second == pb.ScoreUserResponse(decision=pb.DECISION_APPROVED)
    assert repository.save.call_count == 2
