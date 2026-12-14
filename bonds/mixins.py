from decimal import Decimal

from t_tech.invest import MoneyValue


class MoneyFormatterMixin:
    NANO_DIVISOR = Decimal(1_000_000_000)

    def _format_money(
        self,
        money: MoneyValue,
    ) -> str:
        """
        Форматирует денежное значение для вывода.

        :param money: денежное значение T-Tech SDK.
        :return: строка вида `1006.00 ₽`.
        """

        value = self._money_to_decimal(money)

        return f'{value:.2f} ₽'

    def _money_to_decimal(
        self,
        money: MoneyValue,
    ) -> Decimal:
        """
        Конвертирует MoneyValue из SDK в Decimal.

        :param money: денежное значение T-Tech SDK.
        :return: денежное значение в виде `Decimal`.
        """

        return Decimal(money.units) + Decimal(money.nano) / self.NANO_DIVISOR

    def _quotation_to_decimal(
        self,
        quotation,
    ) -> Decimal:
        """
        Конвертирует Quotation из SDK в Decimal.

        :param quotation: значение Quotation из T-Tech SDK.
        :return: значение в виде `Decimal`.
        """

        return Decimal(quotation.units) + Decimal(quotation.nano) / self.NANO_DIVISOR
