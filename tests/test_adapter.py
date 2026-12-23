from datetime import datetime, timezone
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from t_tech.invest import InstrumentIdType, OperationState, OperationType

from bonds.adapter import TinkoffInvestAdapter
from bonds.exceptions import CurrencyRateError, InvestAccountAccessError
from bonds.models import BondCouponEvent, BondInstrument, BondPosition, CouponOperation
from bonds.schemas import MoneyAmount


def make_sdk_money(units: int = 0, nano: int = 0, currency: str = 'rub') -> SimpleNamespace:
    """Создать SDK-подобное денежное значение."""
    return SimpleNamespace(units=units, nano=nano, currency=currency)


def make_sdk_position(
    *,
    figi: str = 'FIGI1',
    quantity: int = 10,
    average_price: int = 900,
    current_price: int = 950,
    currency: str = 'rub',
    instrument_type: str = 'bond',
) -> SimpleNamespace:
    """Создать SDK-подобную позицию портфеля."""
    return SimpleNamespace(
        figi=figi,
        instrument_type=instrument_type,
        quantity=SimpleNamespace(units=quantity),
        average_position_price_fifo=make_sdk_money(units=average_price, currency=currency),
        current_price=make_sdk_money(units=current_price, currency=currency),
    )


def make_sdk_bond(
    *,
    name: str = 'Тестовая облигация БО-П01',
    nominal_units: int = 1000,
    nominal_currency: str = 'rub',
    maturity_date: datetime | None = datetime(2040, 10, 3, tzinfo=timezone.utc),
    coupon_quantity_per_year: int = 2,
    floating_coupon_flag: bool = False,
    amortization_flag: bool = False,
) -> SimpleNamespace:
    """Создать SDK-подобную облигацию."""
    return SimpleNamespace(
        name=name,
        nominal=make_sdk_money(units=nominal_units, currency=nominal_currency),
        maturity_date=maturity_date,
        coupon_quantity_per_year=coupon_quantity_per_year,
        floating_coupon_flag=floating_coupon_flag,
        amortization_flag=amortization_flag,
    )


def make_sdk_coupon(
    *,
    coupon_date: datetime | None = None,
    units: int = 10,
    currency: str = 'rub',
) -> SimpleNamespace:
    """Создать SDK-подобное купонное событие."""
    return SimpleNamespace(
        coupon_date=coupon_date or datetime(2026, 11, 25, tzinfo=timezone.utc),
        pay_one_bond=make_sdk_money(units=units, currency=currency),
    )


def make_sdk_operation(
    *,
    figi: str = 'FIGI1',
    operation_type=OperationType.OPERATION_TYPE_COUPON,
    state=OperationState.OPERATION_STATE_EXECUTED,
    units: int = 10,
    currency: str = 'rub',
) -> SimpleNamespace:
    """Создать SDK-подобную операцию."""
    return SimpleNamespace(
        figi=figi,
        operation_type=operation_type,
        state=state,
        payment=make_sdk_money(units=units, currency=currency),
    )


class TestValidateAccounts:
    """Тесты валидации брокерских счетов при создании адаптера."""
    def test_all_accounts_available_creates_adapter(self, mock_client, make_adapter) -> None:
        adapter = make_adapter(['acc-1', 'acc-2'])

        assert isinstance(adapter, TinkoffInvestAdapter)
        assert adapter._account_ids == ['acc-1', 'acc-2']

    def test_single_available_account_creates_adapter(self, mock_client, make_adapter) -> None:
        adapter = make_adapter(['acc-1'])

        assert adapter._account_ids == ['acc-1']

    def test_one_unavailable_account_raises(self, mock_client, make_adapter) -> None:
        with pytest.raises(InvestAccountAccessError) as exc_info:
            make_adapter(['acc-1', 'unknown-acc'])

        message = str(exc_info.value)
        assert 'unknown-acc' in message
        assert 'acc-1' not in message

    def test_multiple_unavailable_accounts_sorted_in_message(
        self,
        mock_client,
        make_adapter,
    ) -> None:
        """Несколько недоступных — все перечислены и отсортированы."""
        with pytest.raises(InvestAccountAccessError) as exc_info:
            make_adapter(['acc-1', 'unknown-acc-3', 'unknown-acc-1', 'unknown-acc-2'])

        message = str(exc_info.value)

        # Извлекаем список счетов из сообщения после двоеточия
        listed_ids = [acc.strip() for acc in message.split(': ', 1)[1].split(',')]

        assert listed_ids == ['unknown-acc-1', 'unknown-acc-2', 'unknown-acc-3']
        assert 'acc-1' not in listed_ids

    def test_empty_account_ids_creates_adapter(self, mock_client, make_adapter) -> None:
        adapter = make_adapter([])

        assert adapter._account_ids == []

    def test_available_account_of_another_user_raises(self, mock_client, make_adapter) -> None:
        mock_client.users.get_accounts.return_value = MagicMock(
            accounts=[MagicMock(id='my-acc-1')],
        )

        with pytest.raises(InvestAccountAccessError) as exc_info:
            make_adapter(['my-acc-1', 'other-user-acc'])

        assert 'other-user-acc' in str(exc_info.value)

    def test_all_unavailable_accounts_raises(self, mock_client, make_adapter) -> None:
        mock_client.users.get_accounts.return_value = MagicMock(
            accounts=[MagicMock(id='acc-1'), MagicMock(id='acc-2')],
        )

        with pytest.raises(InvestAccountAccessError) as exc_info:
            make_adapter(['foo', 'bar'])

        message = str(exc_info.value)
        assert 'bar' in message
        assert 'foo' in message
        assert 'acc-1' not in message
        assert 'acc-2' not in message


class TestGetBondPositions:
    """Тесты получения позиций по облигациям со всех счетов."""
    def test_empty_accounts_returns_empty_list(self, mock_client, make_adapter) -> None:
        adapter = make_adapter([])

        result = adapter.get_bond_positions()

        assert result == []
        mock_client.operations.get_portfolio.assert_not_called()

    def test_single_account_converts_and_filters_bonds(self, mock_client, make_adapter) -> None:
        """Позиция-облигация конвертируется в доменную модель, остальные пропускаются."""
        bond_position = make_sdk_position(
            figi='FIGI-BOND',
            quantity=7,
            average_price=1000,
            current_price=1050,
        )
        share_position = make_sdk_position(figi='FIGI-SHARE', instrument_type='share')
        mock_client.operations.get_portfolio.return_value = MagicMock(
            positions=[bond_position, share_position],
        )
        adapter = make_adapter(['acc-1'])

        result = adapter.get_bond_positions()

        assert result == [
            BondPosition(
                figi='FIGI-BOND',
                quantity=7,
                average_position_price=Decimal('1000'),
                current_price=Decimal('1050'),
                currency='rub',
            ),
        ]
        mock_client.operations.get_portfolio.assert_called_once_with(account_id='acc-1')

    @pytest.mark.parametrize(
        'available_accounts',
        [['acc-1', 'acc-2', 'acc-3']],
        indirect=True,
    )
    def test_multiple_accounts_preserve_order(self, mock_client, make_adapter) -> None:
        def fake_get_portfolio(account_id: str) -> MagicMock:
            return MagicMock(positions=[make_sdk_position(figi=f'FIGI-{account_id}')])

        mock_client.operations.get_portfolio.side_effect = fake_get_portfolio

        adapter = make_adapter(['acc-1', 'acc-2', 'acc-3'])
        result = adapter.get_bond_positions()

        assert [position.figi for position in result] == ['FIGI-acc-1', 'FIGI-acc-2', 'FIGI-acc-3']
        assert mock_client.operations.get_portfolio.call_count == 3

    def test_error_in_one_account_propagates(self, mock_client, make_adapter) -> None:
        def fake_get_portfolio(account_id: str) -> MagicMock:
            if account_id == 'acc-2':
                raise RuntimeError('boom')
            return MagicMock(positions=[])

        mock_client.operations.get_portfolio.side_effect = fake_get_portfolio

        adapter = make_adapter(['acc-1', 'acc-2'])

        with pytest.raises(RuntimeError, match='boom'):
            adapter.get_bond_positions()

    @pytest.mark.parametrize(
        'available_accounts',
        [['acc-1', 'acc-2', 'acc-3', 'acc-4', 'acc-5']],
        indirect=True,
    )
    def test_max_workers_limits_pool_but_processes_all(
        self,
        available_accounts,
        mock_client,
        make_adapter,
    ) -> None:
        """max_workers меньше N — все N запросов выполняются."""
        mock_client.operations.get_portfolio.side_effect = lambda account_id: MagicMock(
            positions=[make_sdk_position(figi=f'FIGI-{account_id}')],
        )

        adapter = make_adapter(available_accounts, max_workers=2)
        result = adapter.get_bond_positions()

        assert len(result) == 5
        assert mock_client.operations.get_portfolio.call_count == 5


class TestGetBondByFigi:
    """Тесты получения информации об облигации с кешированием."""
    def test_first_call_converts_sdk_bond(self, mock_client, make_adapter) -> None:
        instrument = make_sdk_bond(
            name='Полипласт П02-БО-08',
            nominal_units=100,
            nominal_currency='cny',
            maturity_date=datetime(2027, 1, 22, tzinfo=timezone.utc),
            coupon_quantity_per_year=12,
        )
        mock_client.instruments.bond_by.return_value = MagicMock(instrument=instrument)

        adapter = make_adapter(['acc-1'])
        result = adapter.get_bond_by_figi('FIGI1')

        assert result == BondInstrument(
            name='Полипласт П02-БО-08',
            nominal=MoneyAmount(Decimal('100'), 'cny'),
            maturity_date=datetime(2027, 1, 22, tzinfo=timezone.utc),
            coupon_quantity_per_year=12,
            floating_coupon_flag=False,
            amortization_flag=False,
        )
        mock_client.instruments.bond_by.assert_called_once_with(
            id_type=InstrumentIdType.INSTRUMENT_ID_TYPE_FIGI,
            id='FIGI1',
        )

    def test_repeated_call_uses_cache(self, mock_client, make_adapter) -> None:
        instrument = make_sdk_bond()
        mock_client.instruments.bond_by.return_value = MagicMock(instrument=instrument)

        adapter = make_adapter(['acc-1'], cache_bonds=True)
        first = adapter.get_bond_by_figi('FIGI1')
        second = adapter.get_bond_by_figi('FIGI1')

        assert first is second
        assert mock_client.instruments.bond_by.call_count == 1

    def test_cache_disabled_hits_sdk_each_time(self, mock_client, make_adapter) -> None:
        mock_client.instruments.bond_by.return_value = MagicMock(instrument=make_sdk_bond())

        adapter = make_adapter(['acc-1'], cache_bonds=False)
        first = adapter.get_bond_by_figi('FIGI1')
        second = adapter.get_bond_by_figi('FIGI1')

        assert first == second
        assert mock_client.instruments.bond_by.call_count == 2

    def test_different_figi_cached_separately(self, mock_client, make_adapter) -> None:
        bond_a = make_sdk_bond(name='Облигация A')
        bond_b = make_sdk_bond(name='Облигация B')

        mock_client.instruments.bond_by.side_effect = [
            MagicMock(instrument=bond_a),
            MagicMock(instrument=bond_b),
        ]

        adapter = make_adapter(['acc-1'])
        assert adapter.get_bond_by_figi('FIGI-A').name == 'Облигация A'
        assert adapter.get_bond_by_figi('FIGI-B').name == 'Облигация B'
        assert adapter.get_bond_by_figi('FIGI-A').name == 'Облигация A'
        assert adapter.get_bond_by_figi('FIGI-B').name == 'Облигация B'
        assert mock_client.instruments.bond_by.call_count == 2

    def test_returns_none_when_sdk_returns_none(self, mock_client, make_adapter) -> None:
        """SDK вернул None в instrument — не падаем, возвращаем None."""
        mock_client.instruments.bond_by.return_value = MagicMock(instrument=None)

        adapter = make_adapter(['acc-1'])
        result = adapter.get_bond_by_figi('FIGI1')

        assert result is None


class TestGetBondCoupons:
    """Тесты получения списка купонов облигации."""
    def test_returns_domain_events_from_response(self, mock_client, make_adapter) -> None:
        coupon_date = datetime(2026, 11, 25, tzinfo=timezone.utc)
        events = [make_sdk_coupon(coupon_date=coupon_date, units=10, currency='cny')]
        mock_client.instruments.get_bond_coupons.return_value = MagicMock(events=events)

        adapter = make_adapter(['acc-1'])
        result = adapter.get_bond_coupons('FIGI1')

        assert result == [
            BondCouponEvent(
                coupon_date=coupon_date,
                pay_one_bond=MoneyAmount(Decimal('10'), 'cny'),
            ),
        ]

    def test_returns_empty_list_when_no_events(self, mock_client, make_adapter) -> None:
        mock_client.instruments.get_bond_coupons.return_value = MagicMock(events=[])

        adapter = make_adapter(['acc-1'])
        result = adapter.get_bond_coupons('FIGI1')

        assert result == []

    def test_sdk_error_propagates(self, mock_client, make_adapter) -> None:
        mock_client.instruments.get_bond_coupons.side_effect = RuntimeError('network error')

        adapter = make_adapter(['acc-1'])

        with pytest.raises(RuntimeError, match='network error'):
            adapter.get_bond_coupons('FIGI1')

    def test_repeated_call_uses_cache(self, mock_client, make_adapter) -> None:
        """При включённом кеше события купонов запрашиваются один раз."""
        events = [make_sdk_coupon()]
        mock_client.instruments.get_bond_coupons.return_value = MagicMock(events=events)
        adapter = make_adapter(['acc-1'], cache_bonds=True)

        first = adapter.get_bond_coupons('FIGI1')
        second = adapter.get_bond_coupons('FIGI1')

        assert first == [
            BondCouponEvent(
                coupon_date=datetime(2026, 11, 25, tzinfo=timezone.utc),
                pay_one_bond=MoneyAmount(Decimal('10'), 'rub'),
            ),
        ]
        assert second is first
        mock_client.instruments.get_bond_coupons.assert_called_once_with(figi='FIGI1')

    def test_cache_disabled_hits_sdk_each_time(self, mock_client, make_adapter) -> None:
        """При отключённом кеше события купонов запрашиваются каждый раз."""
        mock_client.instruments.get_bond_coupons.return_value = MagicMock(events=[])
        adapter = make_adapter(['acc-1'], cache_bonds=False)

        adapter.get_bond_coupons('FIGI1')
        adapter.get_bond_coupons('FIGI1')

        assert mock_client.instruments.get_bond_coupons.call_count == 2


class TestGetCurrencyRate:
    """Тесты получения курса валюты к рублю."""
    def test_rub_returns_one_without_sdk(self, mock_client, make_adapter) -> None:
        adapter = make_adapter(['acc-1'])

        result = adapter.get_currency_rate('rub')

        assert result == Decimal(1)
        mock_client.market_data.get_last_prices.assert_not_called()

    def test_cny_rate_from_last_price(self, mock_client, make_adapter, make_money) -> None:
        price = make_money(units=12, nano=345000000)
        mock_client.market_data.get_last_prices.return_value = MagicMock(
            last_prices=[MagicMock(price=price)],
        )
        adapter = make_adapter(['acc-1'])

        result = adapter.get_currency_rate('cny')

        assert result == Decimal('12.345')
        mock_client.market_data.get_last_prices.assert_called_once_with(
            figi=[TinkoffInvestAdapter.CURRENCY_PAIR_FIGI['cny']],
        )

    def test_caches_rate(self, mock_client, make_adapter, make_money) -> None:
        mock_client.market_data.get_last_prices.return_value = MagicMock(
            last_prices=[MagicMock(price=make_money(units=10))],
        )
        adapter = make_adapter(['acc-1'])

        first = adapter.get_currency_rate('cny')
        second = adapter.get_currency_rate('cny')

        assert first == second == Decimal('10')
        mock_client.market_data.get_last_prices.assert_called_once()

    def test_missing_price_raises(self, mock_client, make_adapter) -> None:
        mock_client.market_data.get_last_prices.return_value = MagicMock(last_prices=[])
        adapter = make_adapter(['acc-1'])

        with pytest.raises(CurrencyRateError):
            adapter.get_currency_rate('cny')

    def test_unsupported_currency_raises(self, mock_client, make_adapter) -> None:
        adapter = make_adapter(['acc-1'])

        with pytest.raises(CurrencyRateError):
            adapter.get_currency_rate('jpy')

    def test_sdk_error_propagates(self, mock_client, make_adapter) -> None:
        """Ошибка SDK при запросе курса не маскируется."""
        mock_client.market_data.get_last_prices.side_effect = RuntimeError('network error')
        adapter = make_adapter(['acc-1'])

        with pytest.raises(RuntimeError, match='network error'):
            adapter.get_currency_rate('cny')


class TestGetCouponOperations:
    """Тесты получения исполненных операций выплаты купонов."""
    def test_filters_only_executed_coupon_operations(
        self,
        mock_client: MagicMock,
        make_adapter,
    ) -> None:
        """Оставляются только исполненные операции типа COUPON."""
        operations = [
            make_sdk_operation(figi='FIGI-COUPON', units=10),
            make_sdk_operation(
                figi='FIGI-BUY',
                operation_type=OperationType.OPERATION_TYPE_BUY,
            ),
            make_sdk_operation(
                figi='FIGI-PROGRESS',
                state=OperationState.OPERATION_STATE_PROGRESS,
            ),
        ]
        mock_client.operations.get_operations.return_value = MagicMock(operations=operations)
        adapter = make_adapter(['acc-1'])
        from_date = datetime(2026, 11, 1, tzinfo=timezone.utc)
        to_date = datetime(2026, 11, 19, tzinfo=timezone.utc)

        result = adapter.get_coupon_operations(from_date=from_date, to_date=to_date)

        assert result == [
            CouponOperation(
                figi='FIGI-COUPON',
                payment=MoneyAmount(Decimal('10'), 'rub'),
            ),
        ]
        mock_client.operations.get_operations.assert_called_once_with(
            account_id='acc-1',
            from_=from_date,
            to=to_date,
        )

    @pytest.mark.parametrize(
        'available_accounts',
        [['acc-1', 'acc-2']],
        indirect=True,
    )
    def test_aggregates_operations_from_all_accounts(
        self,
        mock_client: MagicMock,
        make_adapter,
    ) -> None:
        """Операции запрашиваются по всем счетам и объединяются."""
        mock_client.operations.get_operations.side_effect = [
            MagicMock(operations=[make_sdk_operation(figi='FIGI-1', units=10)]),
            MagicMock(operations=[make_sdk_operation(figi='FIGI-2', units=5, currency='cny')]),
        ]
        adapter = make_adapter(['acc-1', 'acc-2'])
        from_date = datetime(2026, 11, 1, tzinfo=timezone.utc)
        to_date = datetime(2026, 11, 19, tzinfo=timezone.utc)

        result = adapter.get_coupon_operations(from_date=from_date, to_date=to_date)

        assert result == [
            CouponOperation(figi='FIGI-1', payment=MoneyAmount(Decimal('10'), 'rub')),
            CouponOperation(figi='FIGI-2', payment=MoneyAmount(Decimal('5'), 'cny')),
        ]
        assert mock_client.operations.get_operations.call_count == 2

    def test_returns_empty_list_when_no_accounts(self, mock_client: MagicMock, make_adapter) -> None:
        adapter = make_adapter([])
        from_date = datetime(2026, 11, 1, tzinfo=timezone.utc)
        to_date = datetime(2026, 11, 19, tzinfo=timezone.utc)

        result = adapter.get_coupon_operations(from_date=from_date, to_date=to_date)

        assert result == []
        mock_client.operations.get_operations.assert_not_called()

    def test_returns_empty_list_when_all_accounts_have_no_operations(
        self,
        mock_client: MagicMock,
        make_adapter,
    ) -> None:
        mock_client.operations.get_operations.return_value = MagicMock(operations=[])
        adapter = make_adapter(['acc-1', 'acc-2'])
        from_date = datetime(2026, 11, 1, tzinfo=timezone.utc)
        to_date = datetime(2026, 11, 19, tzinfo=timezone.utc)

        result = adapter.get_coupon_operations(from_date=from_date, to_date=to_date)

        assert result == []

    def test_sdk_error_propagates(self, mock_client: MagicMock, make_adapter) -> None:
        mock_client.operations.get_operations.side_effect = RuntimeError('network error')
        adapter = make_adapter(['acc-1'])

        with pytest.raises(RuntimeError, match='network error'):
            adapter.get_coupon_operations(
                from_date=datetime(2026, 11, 1, tzinfo=timezone.utc),
                to_date=datetime(2026, 11, 19, tzinfo=timezone.utc),
            )
