from collections.abc import Iterator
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
    client: rpc.CreditScoringServiceStub, dependencies: tuple[Mock, Mock]
) -> None:
    request = pb.ScoreUserRequest(
        user_id=101,
        age=30,
        income=pb.Money(rubles=30_000, hundredths=1),
        amount=pb.Money(rubles=120_000, hundredths=1),
    )

    response, call = client.ScoreUser.with_call(request, timeout=_TIMEOUT)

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
