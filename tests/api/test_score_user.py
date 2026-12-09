from collections.abc import Iterator
from threading import Event
from unittest.mock import Mock, call

import grpc
import pytest

from credit_scoring.application import CreditInfoProvider, EvaluationRepository, ScoreApplication
from credit_scoring.application.errors import (
    CreditServiceDeadlineExceeded,
    CreditServiceError,
    CreditServiceProtocolError,
    CreditServiceUnavailable,
    StorageError,
)
from credit_scoring.domain import (
    CreditInfo,
    Decision,
    EvaluationSnapshot,
    Money,
    RejectionReason,
    ScoreRequest,
    ScoringResult,
)
from credit_scoring.generated import credit_scoring_pb2 as pb
from credit_scoring.generated import credit_scoring_pb2_grpc as rpc
from credit_scoring.transport import create_server

pytestmark = pytest.mark.api
_TIMEOUT = 5


def test_score_user_enums_match_public_schema() -> None:
    assert {f"DECISION_{name}" for name in Decision.__members__} == (
        set(pb.Decision.keys()) - {"DECISION_UNSPECIFIED"}
    )
    assert set(RejectionReason.__members__) == set(pb.RejectionReason.keys()) - {
        "REASON_UNSPECIFIED"
    }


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
    provider, repository = dependencies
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
    repository.save.assert_called_once_with(
        EvaluationSnapshot(
            ScoreRequest(101, 20, Money(29_999, 99), Money(360_000, 1)),
            CreditInfo(101, 599, True),
            ScoringResult(
                Decision.REJECTED,
                (
                    RejectionReason.AGE_OUT_OF_RANGE,
                    RejectionReason.INCOME_TOO_LOW,
                    RejectionReason.AMOUNT_EXCEEDS_LIMIT,
                    RejectionReason.CREDIT_SCORE_TOO_LOW,
                    RejectionReason.OVERDUE_DEBT,
                ),
            ),
        )
    )


def test_score_user_handles_repeated_requests(
    client: rpc.CreditScoringServiceStub,
    dependencies: tuple[Mock, Mock],
    request_message: pb.ScoreUserRequest,
) -> None:
    first, first_call = client.ScoreUser.with_call(request_message, timeout=_TIMEOUT)
    second, second_call = client.ScoreUser.with_call(request_message, timeout=_TIMEOUT)

    _, repository = dependencies
    expected_snapshot = EvaluationSnapshot(
        ScoreRequest(101, 30, Money(30_000, 0), Money(120_000, 0)),
        CreditInfo(101, 700, False),
        ScoringResult(Decision.APPROVED, ()),
    )
    assert first_call.code() == second_call.code() == grpc.StatusCode.OK
    assert first == second == pb.ScoreUserResponse(decision=pb.DECISION_APPROVED)
    assert repository.save.call_args_list == [call(expected_snapshot), call(expected_snapshot)]


def _assert_invalid_request(
    client: rpc.CreditScoringServiceStub,
    request_message: pb.ScoreUserRequest,
    dependencies: tuple[Mock, Mock],
) -> None:
    with pytest.raises(grpc.RpcError) as error:
        client.ScoreUser(request_message, timeout=_TIMEOUT)

    provider, repository = dependencies
    assert error.value.code() == grpc.StatusCode.INVALID_ARGUMENT
    provider.get_user_info.assert_not_called()
    repository.save.assert_not_called()


@pytest.mark.parametrize(
    ("field", "value"),
    [
        pytest.param("user_id", None, id="missing-user-id"),
        pytest.param("age", None, id="missing-age"),
        pytest.param("user_id", 0, id="zero-user-id"),
        pytest.param("user_id", -1, id="negative-user-id"),
    ],
)
def test_score_user_rejects_invalid_scalars(
    client: rpc.CreditScoringServiceStub,
    request_message: pb.ScoreUserRequest,
    dependencies: tuple[Mock, Mock],
    field: str,
    value: int | None,
) -> None:
    if value is None:
        request_message.ClearField(field)
    else:
        setattr(request_message, field, value)

    _assert_invalid_request(client, request_message, dependencies)


@pytest.mark.parametrize("field", ["income", "amount"])
@pytest.mark.parametrize(
    "parts",
    [
        pytest.param(None, id="missing"),
        pytest.param((0, 100), id="hundredths-above-range"),
        pytest.param((0, -100), id="hundredths-below-range"),
        pytest.param((1, -1), id="positive-rubles-negative-hundredths"),
        pytest.param((-1, 1), id="negative-rubles-positive-hundredths"),
    ],
)
def test_score_user_rejects_invalid_money(
    client: rpc.CreditScoringServiceStub,
    request_message: pb.ScoreUserRequest,
    dependencies: tuple[Mock, Mock],
    field: str,
    parts: tuple[int, int] | None,
) -> None:
    if parts is None:
        request_message.ClearField(field)
    else:
        rubles, hundredths = parts
        getattr(request_message, field).CopyFrom(pb.Money(rubles=rubles, hundredths=hundredths))

    _assert_invalid_request(client, request_message, dependencies)


@pytest.mark.parametrize(
    ("field", "value", "reason"),
    [
        pytest.param("age", 0, pb.AGE_OUT_OF_RANGE, id="present-zero-age"),
        pytest.param("amount", 0, pb.AMOUNT_NOT_POSITIVE, id="present-empty-amount"),
        pytest.param("amount", -1, pb.AMOUNT_NOT_POSITIVE, id="negative-amount"),
    ],
)
def test_score_user_accepts_valid_format_with_invalid_business_value(
    client: rpc.CreditScoringServiceStub,
    request_message: pb.ScoreUserRequest,
    field: str,
    value: int,
    reason: int,
) -> None:
    if field == "age":
        request_message.age = value
    else:
        request_message.amount.CopyFrom(pb.Money(hundredths=value))

    response, call = client.ScoreUser.with_call(request_message, timeout=_TIMEOUT)

    assert call.code() == grpc.StatusCode.OK
    assert response == pb.ScoreUserResponse(decision=pb.DECISION_REJECTED, reasons=[reason])


@pytest.mark.parametrize(
    ("failure", "status"),
    [
        pytest.param(CreditServiceUnavailable, grpc.StatusCode.UNAVAILABLE, id="unavailable"),
        pytest.param(
            CreditServiceDeadlineExceeded, grpc.StatusCode.DEADLINE_EXCEEDED, id="deadline"
        ),
        pytest.param(CreditServiceProtocolError, grpc.StatusCode.INTERNAL, id="protocol"),
        pytest.param(CreditServiceError, grpc.StatusCode.INTERNAL, id="other-rpc-error"),
    ],
)
def test_score_user_maps_provider_errors_without_saving(
    client: rpc.CreditScoringServiceStub,
    request_message: pb.ScoreUserRequest,
    dependencies: tuple[Mock, Mock],
    failure: type[CreditServiceError],
    status: grpc.StatusCode,
) -> None:
    provider, repository = dependencies
    provider.get_user_info.side_effect = failure()

    with pytest.raises(grpc.RpcError) as error:
        client.ScoreUser(request_message, timeout=_TIMEOUT)

    assert error.value.code() == status
    provider.get_user_info.assert_called_once_with(101)
    repository.save.assert_not_called()


def test_score_user_reports_save_failure_as_internal(
    client: rpc.CreditScoringServiceStub,
    request_message: pb.ScoreUserRequest,
    dependencies: tuple[Mock, Mock],
) -> None:
    provider, repository = dependencies
    repository.save.side_effect = StorageError()

    with pytest.raises(grpc.RpcError) as error:
        client.ScoreUser(request_message, timeout=_TIMEOUT)

    assert error.value.code() == grpc.StatusCode.INTERNAL
    provider.get_user_info.assert_called_once_with(101)
    assert repository.save.call_count == 1
