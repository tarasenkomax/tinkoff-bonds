from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal


@dataclass(frozen=True)
class MoneyAmount:
    """Денежная сумма в указанной валюте."""

    amount: Decimal
    currency: str = 'rub'

    def to_dict(self) -> dict:
        """Преобразовать DTO в словарь для JSON."""
        return {
            'amount': float(self.amount),
            'currency': self.currency,
        }


@dataclass(frozen=True)
class AggregatedBondPosition:
    """Агрегированная позиция по облигации со всех счетов."""

    figi: str
    quantity: int
    average_position_price: Decimal
    current_price: Decimal
    currency: str = 'rub'


@dataclass(frozen=True)
class BondInstrument:
    """Данные облигации, не зависящие от SDK."""

    name: str
    nominal: MoneyAmount
    maturity_date: datetime | None
    coupon_quantity_per_year: int
    floating_coupon_flag: bool
    amortization_flag: bool


@dataclass(frozen=True)
class BondPosition:
    """Позиция по облигации на одном брокерском счёте."""

    figi: str
    quantity: int
    average_position_price: Decimal
    current_price: Decimal
    currency: str = 'rub'


@dataclass(frozen=True)
class BondCouponEvent:
    """Купонное событие облигации."""

    coupon_date: datetime | None
    pay_one_bond: MoneyAmount


@dataclass(frozen=True)
class CouponOperation:
    """Исполненная операция выплаты купона."""

    figi: str
    payment: MoneyAmount
