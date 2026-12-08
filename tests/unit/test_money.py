from decimal import Decimal, localcontext

import pytest

from credit_scoring.domain import Money

pytestmark = pytest.mark.unit


@pytest.mark.parametrize(
    ("rubles", "hundredths", "expected"),
    [
        pytest.param(30000, 50, "30000.50", id="U10-positive-fraction"),
        pytest.param(0, 0, "0.00", id="U10-zero"),
        pytest.param(0, -1, "-0.01", id="U10-negative-fraction"),
        pytest.param(9223372036854775807, 99, "9223372036854775807.99", id="U10-int64-max"),
        pytest.param(-9223372036854775808, -99, "-9223372036854775808.99", id="U10-int64-min"),
    ],
)
def test_money_round_trips_exact_decimal(rubles: int, hundredths: int, expected: str) -> None:
    money = Money(rubles, hundredths)

    with localcontext(prec=5, Emax=9):
        amount = money.to_decimal()
        restored = Money.from_decimal(amount)

    assert amount == Decimal(expected)
    assert (restored.rubles, restored.hundredths) == (rubles, hundredths)


@pytest.mark.parametrize("amount", ["0.001", "-0.001", "NaN", "Infinity"])
def test_money_rejects_decimal_without_exact_hundredths(amount: str) -> None:
    with pytest.raises(ValueError):
        Money.from_decimal(Decimal(amount))


@pytest.mark.parametrize(
    ("rubles", "hundredths"),
    [
        pytest.param(0, 100, id="U11-too-many-hundredths"),
        pytest.param(0, -100, id="U11-too-few-hundredths"),
        pytest.param(1, -1, id="U11-positive-rubles-negative-hundredths"),
        pytest.param(-1, 1, id="U11-negative-rubles-positive-hundredths"),
    ],
)
def test_money_rejects_invalid_parts(rubles: int, hundredths: int) -> None:
    with pytest.raises(ValueError):
        Money(rubles, hundredths)


@pytest.mark.parametrize(
    ("rubles", "hundredths"),
    [
        pytest.param(9223372036854775808, 0, id="above-int64"),
        pytest.param(-9223372036854775809, 0, id="below-int64"),
        pytest.param(0, Decimal("0.5"), id="noninteger-hundredths"),
        pytest.param(True, 0, id="boolean-rubles"),
    ],
)
def test_money_rejects_parts_outside_wire_types(rubles: int, hundredths: int | Decimal) -> None:
    with pytest.raises(ValueError):
        Money(rubles, hundredths)
