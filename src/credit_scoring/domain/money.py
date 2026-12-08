from dataclasses import dataclass
from decimal import Context, Decimal, InvalidOperation, localcontext
from typing import Self

_INT64_MIN = -(2**63)
_INT64_MAX = 2**63 - 1


@dataclass(frozen=True)
class Money:
    """Сумма в рублях с точностью до сотой доли рубля."""

    rubles: int
    hundredths: int

    def __post_init__(self) -> None:
        if type(self.rubles) is not int or type(self.hundredths) is not int:
            raise ValueError("rubles and hundredths must be integers")
        if not _INT64_MIN <= self.rubles <= _INT64_MAX:
            raise ValueError("rubles must fit in a signed 64-bit integer")
        if not -99 <= self.hundredths <= 99:
            raise ValueError("hundredths must be between -99 and 99")
        if self.rubles * self.hundredths < 0:
            raise ValueError("rubles and hundredths must have the same sign when both are nonzero")

    def to_decimal(self) -> Decimal:
        with localcontext(Context(prec=40)):
            return Decimal(self.rubles) + Decimal(self.hundredths).scaleb(-2)

    @classmethod
    def from_decimal(cls, amount: Decimal) -> Self:
        """Разложить точную сумму на рубли и сотые доли рубля."""
        try:
            with localcontext(Context(prec=40)):
                exact = amount.quantize(Decimal("0.01"))
                if not exact.is_finite() or exact != amount:
                    raise ValueError("amount must be finite and exact to a hundredth")
                rubles = int(exact)
                hundredths = int((exact - rubles).scaleb(2))
        except InvalidOperation as exc:
            raise ValueError("amount is outside the supported range") from exc
        return cls(rubles, hundredths)
