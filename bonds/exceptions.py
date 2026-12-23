class InvestAccountAccessError(Exception):
    """
    Возникает, когда токен не имеет доступа к счёту.
    """

    pass


class CurrencyRateError(Exception):
    """
    Возникает, когда не удалось получить курс валюты к рублю.
    """

    pass
