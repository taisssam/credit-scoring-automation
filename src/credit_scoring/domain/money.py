from dataclasses import dataclass


@dataclass(frozen=True)
class Money:
    rubles: int
    hundredths: int
