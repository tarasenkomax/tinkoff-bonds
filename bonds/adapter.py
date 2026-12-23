from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Any

from t_tech.invest import Client, InstrumentIdType

from bonds.exceptions import CurrencyRateError, InvestAccountAccessError
from bonds.mixins import NANO_DIVISOR, normalize_currency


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

    def get_portfolios(self) -> list[Any]:
        """
        Вернуть портфели по всем брокерским счетам.

        Запросы выполняются параллельно (gRPC-канал SDK потокобезопасен).

        :return: список портфелей в порядке `self._account_ids`
        """

        if not self._account_ids:
            return []

        if len(self._account_ids) == 1:
            return [self._get_portfolio(self._account_ids[0])]

        workers = min(self._max_workers, len(self._account_ids))
        with ThreadPoolExecutor(max_workers=workers) as pool:
            return list(pool.map(self._get_portfolio, self._account_ids))

    def _get_portfolio(self, account_id: str) -> Any:
        """
        Запросить портфель по одному счёту.

        :param account_id: идентификатор брокерского счёта
        :return: портфель из SDK
        """
        return self._client.operations.get_portfolio(account_id=account_id)

    def get_bond_by_figi(self, figi: str) -> Any:
        """
        Получить информацию об облигации по FIGI.

        :param figi: FIGI инструмента
        :return: информация об облигации из SDK
        """

        if self._cache_bonds:
            cached = self._bond_cache.get(figi)
            if cached is not None:
                return cached

        instrument = self._client.instruments.bond_by(
            id_type=InstrumentIdType.INSTRUMENT_ID_TYPE_FIGI,
            id=figi,
        ).instrument

        if self._cache_bonds:
            self._bond_cache[figi] = instrument

        return instrument

    def get_bond_coupons(self, figi: str) -> list[Any]:
        """
        Вернуть список купонов облигации.

        :param figi: FIGI облигации
        :return: список купонных выплат
        """
        if self._cache_bonds:
            cached = self._coupons_cache.get(figi)
            if cached is not None:
                return cached

        response = self._client.instruments.get_bond_coupons(figi=figi)
        events = response.events

        if self._cache_bonds:
            self._coupons_cache[figi] = events

        return events

    def get_next_bond_coupon(self, figi: str) -> Any | None:
        """
        Вернуть ближайший купон по облигации.

        Реализован поверх `get_bond_coupons`, чтобы не делать
        лишний HTTP-запрос при повторных вызовах.

        :param figi: FIGI облигации
        :return: ближайшая купонная выплата или `None`, если её нет
        """

        now = datetime.now(timezone.utc)

        upcoming = [
            coupon for coupon in self.get_bond_coupons(figi)
            if coupon.coupon_date is not None and now <= coupon.coupon_date <= now + timedelta(days=366)
        ]

        if not upcoming:
            return None

        return min(upcoming, key=lambda coupon: coupon.coupon_date)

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

    def get_operations(
        self,
        account_id: str,
        from_date: datetime,
        to_date: datetime,
    ) -> list[Any]:
        """
        Получить операции по брокерскому счёту за указанный период.

        :param account_id: идентификатор брокерского счёта
        :param from_date: начало периода
        :param to_date: конец периода
        :return: список операций
        """
        response = self._client.operations.get_operations(
            account_id=account_id,
            from_=from_date,
            to=to_date,
        )
        return response.operations

    def get_all_operations(
        self,
        from_date: datetime,
        to_date: datetime,
    ) -> list[Any]:
        """
        Получить операции по всем брокерским счетам за указанный период.

        :param from_date: начало периода
        :param to_date: конец периода
        :return: общий список операций
        """
        operations = []

        for account_id in self._account_ids:
            operations.extend(
                self.get_operations(
                    account_id=account_id,
                    from_date=from_date,
                    to_date=to_date,
                ),
            )

        return operations
