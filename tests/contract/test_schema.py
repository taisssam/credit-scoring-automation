import pytest

from credit_scoring.generated import credit_scoring_pb2 as pb

pytestmark = pytest.mark.contract


@pytest.mark.parametrize("field", ["income", "amount"])
@pytest.mark.parametrize(
    ("rubles", "hundredths"),
    [
        pytest.param(30000, 50, id="C06-positive-fraction"),
        pytest.param(0, 0, id="C06-present-zero"),
        pytest.param(0, -1, id="C06-negative-fraction"),
        pytest.param(9223372036854775807, 99, id="C06-int64-max"),
        pytest.param(-9223372036854775808, -99, id="C06-int64-min"),
    ],
)
def test_money_round_trip(field: str, rubles: int, hundredths: int) -> None:
    request = pb.ScoreUserRequest(
        user_id=101,
        age=30,
        income=pb.Money(rubles=30000),
        amount=pb.Money(rubles=120000),
    )
    getattr(request, field).CopyFrom(pb.Money(rubles=rubles, hundredths=hundredths))

    restored = pb.ScoreUserRequest.FromString(request.SerializeToString())

    assert restored.HasField(field)
    restored_money = getattr(restored, field)
    assert (restored_money.rubles, restored_money.hundredths) == (rubles, hundredths)


@pytest.mark.parametrize(
    "field",
    [
        pytest.param("income", id="C06-missing-income"),
        pytest.param("amount", id="C06-missing-amount"),
    ],
)
def test_missing_money_stays_missing(field: str) -> None:
    request = pb.ScoreUserRequest(
        user_id=101,
        age=30,
        income=pb.Money(rubles=30000),
        amount=pb.Money(rubles=120000),
    )
    request.ClearField(field)

    restored = pb.ScoreUserRequest.FromString(request.SerializeToString())

    assert not restored.HasField(field)
