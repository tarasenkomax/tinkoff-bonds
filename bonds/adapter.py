from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from decimal import Decimal
from typing import Any

from t_tech.invest import Client, InstrumentIdType, OperationState, OperationType

from bonds.exceptions import CurrencyRateError, InvestAccountAccessError
from bonds.models import (
    BondCouponEvent,
    BondInstrument,
    BondPosition,
    CouponOperation,
    MoneyAmount,
)
from bonds.money import (
    NANO_DIVISOR,
    get_money_currency,
    money_to_decimal,
    normalize_currency,
)


class TinkoffInvestAdapter:
    """
    Адаптер работы с конкретным брокерским счётом.

    Скрывает детали SDK от бизнес-кода.
    """

    CURRENCY_PAIR_FIGI = {
        'cny': 'BBG0013HRTL0',  # CNYRUB_TOM
    }

    def __init__(
        self,
        client: Client,
        account_ids: list[str],
        *,
        max_workers: int = 8,
        cache_bonds: bool = True,
    ) -> None:
        """
        :param client: авторизованный SDK клиент
        :param account_ids: идентификаторы брокерских счетов
        :param max_workers: максимальное количество потоков для параллельных запросов портфелей
        :param cache_bonds: кешировать ли справочные данные об облигациях (bond_by / get_bond_coupons) внутри адаптера
        """

        self._client = client
        self._account_ids = account_ids

        self._max_workers = max_workers
        self._cache_bonds = cache_bonds

        self._bond_cache: dict[str, Any] = {}
        self._coupons_cache: dict[str, list[Any]] = {}
        self._currency_rates_cache: dict[str, Decimal] = {}

        self._validate_accounts()

    def _validate_accounts(self) -> None:
        """
        Проверить доступность всех указанных счетов.

        :raises InvestAccountAccessError: если хотя бы один счёт недоступен
        """

        accounts = self._client.users.get_accounts()
        available_ids = {account.id for account in accounts.accounts}

        unavailable_ids = set(self._account_ids) - available_ids
        if unavailable_ids:
            raise InvestAccountAccessError(
                f"Недоступны брокерские счета: {', '.join(sorted(unavailable_ids))}",
            )

    def get_bond_positions(self) -> list[BondPosition]:
        """
        Вернуть позиции по облигациям со всех брокерских счетов.

        Запросы портфелей выполняются параллельно (gRPC-канал SDK потокобезопасен).

        :return: список позиций по облигациям
        """
        if not self._account_ids:
            return []

        if len(self._account_ids) == 1:
            portfolios = [self._get_portfolio(self._account_ids[0])]
        else:
            workers = min(self._max_workers, len(self._account_ids))
            with ThreadPoolExecutor(max_workers=workers) as pool:
                portfolios = list(pool.map(self._get_portfolio, self._account_ids))

        positions: list[BondPosition] = []

        for portfolio in portfolios:
            for position in portfolio.positions:
                if position.instrument_type != 'bond':
                    continue

                price = position.average_position_price_fifo
                positions.append(
                    BondPosition(
                        figi=position.figi,
                        quantity=position.quantity.units,
                        average_position_price=money_to_decimal(price),
                        current_price=money_to_decimal(position.current_price),
                        currency=get_money_currency(price),
                    ),
                )

        return positions

    def _get_portfolio(self, account_id: str) -> Any:
        """
        Запросить портфель по одному счёту.

        :param account_id: идентификатор брокерского счёта
        :return: портфель из SDK
        """
        return self._client.operations.get_portfolio(account_id=account_id)

    def get_bond_by_figi(self, figi: str) -> BondInstrument | None:
        """
        Получить информацию об облигации по FIGI.

        :param figi: FIGI инструмента
        :return: информация об облигации или `None`
        """

        if self._cache_bonds:
            cached = self._bond_cache.get(figi)
            if cached is not None:
                return cached

        instrument = self._client.instruments.bond_by(
            id_type=InstrumentIdType.INSTRUMENT_ID_TYPE_FIGI,
            id=figi,
        ).instrument

        if instrument is None:
            return None

        bond = BondInstrument(
            name=instrument.name,
            nominal=MoneyAmount(
                amount=money_to_decimal(instrument.nominal),
                currency=get_money_currency(instrument.nominal),
            ),
            maturity_date=instrument.maturity_date or None,
            coupon_quantity_per_year=instrument.coupon_quantity_per_year,
            floating_coupon_flag=instrument.floating_coupon_flag,
            amortization_flag=instrument.amortization_flag,
        )

        if self._cache_bonds:
            self._bond_cache[figi] = bond

        return bond

    def get_bond_coupons(self, figi: str) -> list[BondCouponEvent]:
        """
        Вернуть список купонов облигации.

        :param figi: FIGI облигации
        :return: список купонных событий
        """
        if self._cache_bonds:
            cached = self._coupons_cache.get(figi)
            if cached is not None:
                return cached

        response = self._client.instruments.get_bond_coupons(figi=figi)
        events = [
            BondCouponEvent(
                coupon_date=event.coupon_date,
                pay_one_bond=MoneyAmount(
                    amount=money_to_decimal(event.pay_one_bond),
                    currency=get_money_currency(event.pay_one_bond),
                ),
            ) for event in response.events
        ]

        if self._cache_bonds:
            self._coupons_cache[figi] = events

        return events

    def get_currency_rate(self, currency: str) -> Decimal:
        """
        Получить текущий курс валюты к рублю.

        :param currency: код валюты, например `cny`
        :return: сколько рублей стоит одна единица валюты
        :raises CurrencyRateError: если валюта не поддерживается или курс недоступен
        """
        code = normalize_currency(currency)

        if code == 'rub':
            return Decimal(1)

        if code in self._currency_rates_cache:
            return self._currency_rates_cache[code]

        figi = self.CURRENCY_PAIR_FIGI.get(code)
        if figi is None:
            raise CurrencyRateError(f'Не найден инструмент для курса валюты {code.upper()} к рублю')

        response = self._client.market_data.get_last_prices(figi=[figi])
        last_prices = response.last_prices

        if not last_prices:
            raise CurrencyRateError(f'Нет цены для курса валюты {code.upper()} к рублю')

        price = last_prices[0].price
        rate = Decimal(price.units) + Decimal(price.nano) / NANO_DIVISOR

        self._currency_rates_cache[code] = rate

        return rate

    def get_coupon_operations(
        self,
        from_date: datetime,
        to_date: datetime,
    ) -> list[CouponOperation]:
        """
        Получить исполненные операции выплаты купонов за указанный период.

        :param from_date: начало периода
        :param to_date: конец периода
        :return: список купонных операций по всем счетам
        """
        operations: list[CouponOperation] = []

        for account_id in self._account_ids:
            response = self._client.operations.get_operations(
                account_id=account_id,
                from_=from_date,
                to=to_date,
            )
            for operation in response.operations:
                if (operation.operation_type == OperationType.OPERATION_TYPE_COUPON
                        and operation.state == OperationState.OPERATION_STATE_EXECUTED):
                    operations.append(
                        CouponOperation(
                            figi=operation.figi,
                            payment=MoneyAmount(
                                amount=money_to_decimal(operation.payment),
                                currency=get_money_currency(operation.payment),
                            ),
                        ),
                    )

        return operations
