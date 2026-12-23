from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock

import pytest
from faker import Faker

from bonds.adapter import TinkoffInvestAdapter
from bonds.models import (
    AggregatedBondPosition,
    BondCouponEvent,
    BondInstrument,
    BondPosition,
    MoneyAmount,
)
from bonds.report import BondReport
from bonds.schemas import BondInfo, BondPortfolioInfo, CouponMonth
from bonds.service import _BondMetrics


fake = Faker('ru_RU')


@pytest.fixture
def make_figi():
    """Фабрика уникальных FIGI."""
    def _make() -> str:
        return f'BBG{fake.random_number(digits=6, fix_len=True)}{fake.lexify("????").upper()}'

    return _make


@pytest.fixture
def available_accounts(request) -> list[str]:
    """
    Список доступных счетов.

    По умолчанию — `['acc-1', 'acc-2']`. Тесты могут переопределить
    значение через `@pytest.mark.parametrize(..., indirect=True)`.
    """
    return getattr(request, 'param', ['acc-1', 'acc-2'])


@pytest.fixture
def mock_client(available_accounts: list[str]) -> MagicMock:
    """Мок SDK-клиента с настраиваемым списком доступных счетов."""
    client = MagicMock()
    client.users.get_accounts.return_value = MagicMock(
        accounts=[MagicMock(id=acc_id) for acc_id in available_accounts],
    )
    return client


@pytest.fixture
def make_adapter(mock_client: MagicMock):
    """Фабрика адаптеров для тестов."""
    def _make(
        account_ids: list[str],
        *,
        cache_bonds: bool = True,
        max_workers: int = 8,
    ) -> TinkoffInvestAdapter:
        return TinkoffInvestAdapter(
            client=mock_client,
            account_ids=account_ids,
            max_workers=max_workers,
            cache_bonds=cache_bonds,
        )

    return _make


@pytest.fixture
def make_coupon():
    """Фабрика купонных событий."""
    def _make(
        days: int = 30,
        *,
        pay_one_bond_units: int = 10,
        pay_one_bond_currency: str = 'rub',
        coupon_date: datetime | None = None,
    ) -> BondCouponEvent:
        event_date = coupon_date if coupon_date is not None else datetime.now(timezone.utc) + timedelta(days=days)

        return BondCouponEvent(
            coupon_date=event_date,
            pay_one_bond=MoneyAmount(Decimal(pay_one_bond_units), pay_one_bond_currency),
        )

    return _make


@pytest.fixture
def make_money():
    """Фабрика MoneyValue."""
    def _make(units: int = 0, nano: int = 0, currency: str = 'rub') -> MagicMock:
        money = MagicMock()
        money.units = units
        money.nano = nano
        money.currency = currency
        return money

    return _make


@pytest.fixture
def make_money_amount():
    """Фабрика MoneyAmount."""
    def _make(amount: Decimal = Decimal('0'), currency: str = 'rub') -> MoneyAmount:
        return MoneyAmount(amount=amount, currency=currency)

    return _make


@pytest.fixture
def make_bond():
    """Фабрика доменной модели облигации."""
    default_maturity = datetime(2040, 10, 3, tzinfo=timezone.utc)

    def _make(
        *,
        name: str | None = None,
        maturity_date: datetime | None = default_maturity,
        nominal_units: int = 1000,
        nominal_currency: str = 'rub',
        coupon_quantity_per_year: int = 2,
        floating_coupon_flag: bool = False,
        amortization_flag: bool = False,
    ) -> BondInstrument:
        return BondInstrument(
            name=name or fake.company() + ' БО-П01',
            nominal=MoneyAmount(Decimal(nominal_units), nominal_currency),
            maturity_date=maturity_date,
            coupon_quantity_per_year=coupon_quantity_per_year,
            floating_coupon_flag=floating_coupon_flag,
            amortization_flag=amortization_flag,
        )

    return _make


@pytest.fixture
def make_position(make_figi):
    """Фабрика доменной модели позиции по облигации."""
    def _make(
        *,
        figi: str | None = None,
        quantity_units: int = 10,
        average_price_units: int = 900,
        current_price_units: int = 950,
        currency: str = 'rub',
    ) -> BondPosition:
        return BondPosition(
            figi=figi or make_figi(),
            quantity=quantity_units,
            average_position_price=Decimal(average_price_units),
            current_price=Decimal(current_price_units),
            currency=currency,
        )

    return _make


@pytest.fixture
def make_aggregated_position(make_figi):
    """Фабрика AggregatedBondPosition."""
    def _make(
        *,
        figi: str | None = None,
        quantity: int = 10,
        average_position_price: Decimal = Decimal('900'),
        current_price: Decimal = Decimal('950'),
        currency: str = 'rub',
    ) -> AggregatedBondPosition:
        return AggregatedBondPosition(
            figi=figi or make_figi(),
            quantity=quantity,
            average_position_price=average_position_price,
            current_price=current_price,
            currency=currency,
        )

    return _make


@pytest.fixture
def make_adapter_mock():
    """Мок TinkoffInvestAdapter с настраиваемыми ответами."""
    def _make(
        *,
        portfolios: list[Any] | None = None,
        positions: list[Any] | None = None,
        bonds_by_figi: dict[str, Any | None] | None = None,
        next_coupons_by_figi: dict[str, Any | None] | None = None,
        coupon_events_by_figi: dict[str, list[Any]] | None = None,
        operations: list[Any] | None = None,
        currency_rates: dict[str, Decimal] | None = None,
    ) -> MagicMock:
        adapter = MagicMock()
        bond_positions = list(positions or [])
        for portfolio in portfolios or []:
            bond_positions.extend(portfolio.positions)
        adapter.get_bond_positions.return_value = bond_positions

        adapter.get_bond_by_figi.side_effect = lambda figi: (bonds_by_figi or {}).get(figi)
        events_by_figi = {figi: list(events) for figi, events in (coupon_events_by_figi or {}).items()}
        for figi, coupon in (next_coupons_by_figi or {}).items():
            if figi not in events_by_figi:
                events_by_figi[figi] = [coupon] if coupon is not None else []
        adapter.get_bond_coupons.side_effect = lambda figi: events_by_figi.get(figi, [])
        adapter.get_coupon_operations.return_value = operations or []
        rates = {key.lower(): value for key, value in (currency_rates or {}).items()}
        adapter.get_currency_rate.side_effect = lambda currency: rates.get(currency.lower(), Decimal(1))

        return adapter

    return _make


@pytest.fixture
def make_portfolio():
    """Фабрика PortfolioResponse с набором позиций."""
    def _make(*positions: MagicMock) -> MagicMock:
        portfolio = MagicMock()
        portfolio.positions = list(positions)
        return portfolio

    return _make


@pytest.fixture
def make_report() -> BondReport:
    """Фабрика отчета (возвращает готовый экземпляр)."""
    return BondReport()


@pytest.fixture
def make_bond_info():
    """
    Фабрика DTO с информацией об облигации.

    :param name: название (по умолчанию генерируется)
    :param rating: рейтинг (по умолчанию генерируется)
    :param portfolio_percent: доля облигации в процентах
    :param company_portfolio_percent: доля компании в процентах или None
    """
    def _make(
        *,
        name: str | None = None,
        rating: str | None = None,
        maturity_date: date | None = date(2040, 10, 3),
        nominal: MoneyAmount | None = None,
        amortization: bool = False,
        floater: bool = False,
        buy_price: MoneyAmount | None = None,
        buy_price_in_bond_currency: MoneyAmount | None = None,
        quantity: int | None = None,
        coupons_per_year: int | None = None,
        next_coupon_before_tax: MoneyAmount | None = None,
        next_coupon_after_tax: MoneyAmount | None = None,
        portfolio_percent: Decimal = Decimal('2.50'),
        company_portfolio_percent: Decimal | None = None,
        yield_to_maturity_before_tax: Decimal = Decimal('15.12'),
        yield_to_maturity_after_tax: Decimal = Decimal('13.15'),
        coupon_yield_before_tax: Decimal = Decimal('14.22'),
        coupon_yield_after_tax: Decimal = Decimal('12.37'),
    ) -> BondInfo:
        return BondInfo(
            name=name or f'{fake.company()} БО-П{fake.random_int(1, 99):02d}',
            rating=rating or fake.random_element(elements=('AAA', 'AA+', 'A', 'BBB+', 'BBB-')),
            maturity_date=maturity_date,
            nominal=nominal or MoneyAmount(Decimal('1000.00'), 'rub'),
            amortization=amortization,
            floater=floater,
            buy_price=buy_price or MoneyAmount(Decimal('900.00'), 'rub'),
            buy_price_in_bond_currency=buy_price_in_bond_currency,
            quantity=quantity or fake.random_int(1, 100),
            coupons_per_year=coupons_per_year or fake.random_int(1, 12),
            next_coupon_before_tax=next_coupon_before_tax or MoneyAmount(Decimal('30.00'), 'rub'),
            next_coupon_after_tax=next_coupon_after_tax or MoneyAmount(Decimal('26.10'), 'rub'),
            portfolio_percent=portfolio_percent,
            company_portfolio_percent=company_portfolio_percent,
            yield_to_maturity_before_tax=yield_to_maturity_before_tax,
            yield_to_maturity_after_tax=yield_to_maturity_after_tax,
            coupon_yield_before_tax=coupon_yield_before_tax,
            coupon_yield_after_tax=coupon_yield_after_tax,
        )

    return _make


@pytest.fixture
def make_portfolio_info():
    """
    Фабрика DTO со сводной информацией по портфелю.
    """
    def _make(
        *,
        total_quantity: int = 100,
        total_invested: Decimal = Decimal('100000'),
        current_value: Decimal = Decimal('105000'),
        change_percent: Decimal = Decimal('5.00'),
        coupon_yield_before_tax: Decimal = Decimal('15.00'),
        coupon_yield_after_tax: Decimal = Decimal('13.05'),
        yield_to_maturity_before_tax: Decimal = Decimal('16.00'),
        yield_to_maturity_after_tax: Decimal = Decimal('13.92'),
        annual_income_before_tax: Decimal = Decimal('15000'),
        annual_income_after_tax: Decimal = Decimal('13050'),
        monthly_income_before_tax: Decimal = Decimal('1250'),
        monthly_income_after_tax: Decimal = Decimal('1087.50'),
    ) -> BondPortfolioInfo:
        return BondPortfolioInfo(
            total_quantity=total_quantity,
            total_invested=MoneyAmount(total_invested, 'rub'),
            current_value=MoneyAmount(current_value, 'rub'),
            change_percent=change_percent,
            coupon_yield_before_tax=coupon_yield_before_tax,
            coupon_yield_after_tax=coupon_yield_after_tax,
            yield_to_maturity_before_tax=yield_to_maturity_before_tax,
            yield_to_maturity_after_tax=yield_to_maturity_after_tax,
            annual_income_before_tax=MoneyAmount(annual_income_before_tax, 'rub'),
            annual_income_after_tax=MoneyAmount(annual_income_after_tax, 'rub'),
            monthly_income_before_tax=MoneyAmount(monthly_income_before_tax, 'rub'),
            monthly_income_after_tax=MoneyAmount(monthly_income_after_tax, 'rub'),
        )

    return _make


@pytest.fixture
def make_coupon_metric(make_bond):
    """Фабрика метрик облигации для тестирования купонного календаря."""
    def _make(
        *,
        figi: str = 'figi-1',
        name: str = 'Тестовая облигация',
        quantity: int = 2,
        next_coupon: Decimal = Decimal('10'),
        next_coupon_currency: str = 'rub',
        nominal_currency: str = 'rub',
        floating_coupon_flag: bool = False,
    ) -> _BondMetrics:
        return _BondMetrics(
            position=AggregatedBondPosition(
                figi=figi,
                quantity=quantity,
                average_position_price=Decimal('0'),
                current_price=Decimal('0'),
            ),
            bond=make_bond(
                name=name,
                nominal_currency=nominal_currency,
                floating_coupon_flag=floating_coupon_flag,
            ),
            next_coupon=next_coupon,
            next_coupon_currency=next_coupon_currency,
            ytm_before_tax=Decimal('0'),
            ytm_after_tax=Decimal('0'),
            coupon_yield_before_tax=Decimal('0'),
            coupon_yield_after_tax=Decimal('0'),
            annual_coupon_before_tax=Decimal('0'),
            annual_coupon_after_tax=Decimal('0'),
        )

    return _make


@pytest.fixture
def portfolio_json_str() -> str:
    """Возвращает содержимое тестового JSON-файла с портфелем. """
    fixture_path = Path(__file__).parent / 'fixtures' / 'portfolio.json'

    with open(fixture_path, 'r', encoding='utf-8') as f:
        return f.read()


@pytest.fixture
def coupon_calendar_json_str() -> str:
    """Возвращает содержимое тестового JSON-файла с купонным календарём."""
    fixture_path = Path(__file__).parent / 'fixtures' / 'coupon_calendar.json'

    with open(fixture_path, 'r', encoding='utf-8') as f:
        return f.read()


@pytest.fixture
def make_coupon_month():
    """Фабрика для создания тестового месяца купонного календаря."""
    def _make_coupon_month(remaining_amount: Decimal) -> CouponMonth:
        return CouponMonth(
            year=2026,
            month=11,
            total_amount=MoneyAmount(Decimal('1000.00'), 'rub'),
            days=[],
            paid_amount=MoneyAmount(Decimal('800.00'), 'rub'),
            remaining_amount=MoneyAmount(remaining_amount, 'rub'),
        )

    return _make_coupon_month
