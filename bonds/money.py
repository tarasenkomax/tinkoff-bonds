from decimal import Decimal

from t_tech.invest import MoneyValue


NANO_DIVISOR = Decimal(1_000_000_000)
DEFAULT_CURRENCY = 'rub'

CURRENCY_SYMBOLS = {
    'rub': '₽',
    'cny': '¥',
    'usd': '$',
    'eur': '€',
}


def normalize_currency(currency: str | None) -> str:
    """
    Привести код валюты к нижнему регистру.

    :param currency: код валюты из SDK или `None`
    :return: код валюты в нижнем регистре, по умолчанию `rub`
    """
    if not isinstance(currency, str) or not currency:
        return DEFAULT_CURRENCY

    return currency.lower()


def get_money_currency(money: MoneyValue) -> str:
    """
    Получить нормализованный код валюты из денежного значения.

    :param money: денежное значение T-Tech SDK
    :return: код валюты в нижнем регистре
    """
    return normalize_currency(getattr(money, 'currency', None))


def get_currency_symbol(currency: str | None) -> str:
    """
    Вернуть символ валюты для вывода.

    :param currency: код валюты
    :return: символ валюты или код в верхнем регистре, если символ не задан
    """
    code = normalize_currency(currency)

    return CURRENCY_SYMBOLS.get(code, code.upper())


def money_to_decimal(money: MoneyValue) -> Decimal:
    """
    Конвертировать MoneyValue из SDK в Decimal.

    :param money: денежное значение T-Tech SDK
    :return: денежное значение в виде `Decimal`
    """
    return Decimal(money.units) + Decimal(money.nano) / NANO_DIVISOR
