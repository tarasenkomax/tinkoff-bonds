from dataclasses import dataclass, fields
from datetime import date
from decimal import Decimal

from t_tech.invest.schemas import Bond


def _serialize_field(value):
    """Преобразовать значение DTO в JSON-совместимый формат."""
    if isinstance(value, MoneyAmount):
        return value.to_dict()
    if isinstance(value, Decimal):
        return float(value)
    return value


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
class BondInfo:
    """Информация об облигации."""

    name: str
    rating: str
    maturity_date: str
    nominal: MoneyAmount
    amortization: str
    floater: str
    buy_price: MoneyAmount
    buy_price_in_bond_currency: MoneyAmount | None
    quantity: int
    coupons_per_year: int
    next_coupon_before_tax: MoneyAmount
    next_coupon_after_tax: MoneyAmount
    portfolio_percent: Decimal
    company_portfolio_percent: Decimal | None
    yield_to_maturity_before_tax: Decimal
    yield_to_maturity_after_tax: Decimal
    coupon_yield_before_tax: Decimal
    coupon_yield_after_tax: Decimal

    def to_dict(self) -> dict:
        """Преобразовать DTO в словарь для JSON."""
        return {field.name: _serialize_field(getattr(self, field.name)) for field in fields(self)}


@dataclass(frozen=True)
class BondPortfolioInfo:
    """Сводная информация по облигационному портфелю."""

    total_quantity: int
    total_invested: MoneyAmount
    current_value: MoneyAmount
    change_percent: Decimal
    coupon_yield_before_tax: Decimal
    coupon_yield_after_tax: Decimal
    yield_to_maturity_before_tax: Decimal
    yield_to_maturity_after_tax: Decimal
    annual_income_before_tax: MoneyAmount
    annual_income_after_tax: MoneyAmount
    monthly_income_before_tax: MoneyAmount
    monthly_income_after_tax: MoneyAmount

    def to_dict(self) -> dict:
        """Преобразовать DTO в словарь для JSON."""
        return {field.name: _serialize_field(getattr(self, field.name)) for field in fields(self)}


@dataclass(frozen=True)
class _BondMetrics:
    """
    Сырые метрики по одной облигации.

    Считаются один раз в `BondService._collect_bond_metrics` и переиспользуются в
    `BondService._get_bonds` и `BondService._get_portfolio_info`.
    """

    position: AggregatedBondPosition
    bond: Bond
    next_coupon: Decimal
    ytm_before_tax: Decimal
    ytm_after_tax: Decimal
    coupon_yield_before_tax: Decimal
    coupon_yield_after_tax: Decimal
    annual_coupon_before_tax: Decimal
    annual_coupon_after_tax: Decimal
    next_coupon_currency: str = 'rub'


@dataclass(frozen=True)
class CouponPayment:
    """Купонная выплата по одной облигации."""

    bond_name: str
    quantity: int
    coupon_per_bond: MoneyAmount
    total_amount: MoneyAmount

    def to_dict(self) -> dict:
        """Преобразовать DTO в словарь для JSON."""
        return {
            'bond_name': self.bond_name,
            'quantity': self.quantity,
            'coupon_per_bond': self.coupon_per_bond.to_dict(),
            'total_amount': self.total_amount.to_dict(),
        }


@dataclass(frozen=True)
class CouponDay:
    """Купонные выплаты за один календарный день."""

    date: date
    label: str
    is_today: bool
    payments: list[CouponPayment]

    def to_dict(self) -> dict:
        """Преобразовать DTO в словарь для JSON."""
        return {
            'date': self.date.isoformat(),
            'label': self.label,
            'is_today': self.is_today,
            'payments': [payment.to_dict() for payment in self.payments],
        }


@dataclass(frozen=True)
class CouponMonth:
    """Сводная информация о купонных выплатах за месяц."""

    year: int
    month: int
    name: str
    is_current_month: bool
    total_amount: MoneyAmount
    days: list[CouponDay]
    paid_amount: MoneyAmount | None = None
    remaining_amount: MoneyAmount | None = None

    def to_dict(self) -> dict:
        """Преобразовать DTO в словарь для JSON."""
        data = {
            'year': self.year,
            'month': self.month,
            'name': self.name,
            'is_current_month': self.is_current_month,
            'total_amount': self.total_amount.to_dict(),
            'days': [day.to_dict() for day in self.days],
        }

        if self.is_current_month:
            data.update(
                {
                    'paid_amount': _serialize_field(self.paid_amount),
                    'remaining_amount': _serialize_field(self.remaining_amount),
                }
            )

        return data


@dataclass(frozen=True)
class CouponCalendar:
    """Календарь купонных выплат."""

    current_date: date
    months: list[CouponMonth]

    def to_dict(self) -> dict:
        """Преобразовать DTO в словарь для JSON."""
        return {
            'current_date': self.current_date.isoformat(),
            'months': [month.to_dict() for month in self.months],
        }
