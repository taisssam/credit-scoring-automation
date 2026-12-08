import pytest

from credit_scoring.domain import Money

pytestmark = pytest.mark.unit


def test_money_rejects_out_of_range_hundredths() -> None:
    with pytest.raises(ValueError):
        Money(0, 100)
