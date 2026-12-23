import json
import os
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from bonds.models import MoneyAmount
from bonds.money import get_currency_symbol
from bonds.schemas import (
    BondInfo,
    BondPortfolioInfo,
    CouponDay,
    CouponMonth,
    CouponPayment,
)


class BondReport:
    """Класс для форматирования и вывода отчета по облигациям в консоль."""

    COLOR_GREEN = '\033[32m'
    COLOR_RED = '\033[31m'
    COLOR_RESET = '\033[0m'
    COLOR_YELLOW = '\033[33m'
    COLOR_LIGHT_YELLOW = '\033[93m'

    MONTH_NAMES = (
        'ЯНВАРЬ',
        'ФЕВРАЛЬ',
        'МАРТ',
        'АПРЕЛЬ',
        'МАЙ',
        'ИЮНЬ',
        'ИЮЛЬ',
        'АВГУСТ',
        'СЕНТЯБРЬ',
        'ОКТЯБРЬ',
        'НОЯБРЬ',
        'ДЕКАБРЬ',
    )

    INDEX_WIDTH = 5
    NAME_WIDTH = 32
    RATING_WIDTH = 10
    MATURITY_WIDTH = 12
    NOMINAL_WIDTH = 14
    AMORTIZATION_WIDTH = 8
    FLOATER_WIDTH = 10
    BUY_PRICE_WIDTH = 24
    QUANTITY_WIDTH = 8
    COUPONS_WIDTH = 10
    COUPON_WIDTH = 22
    PORTFOLIO_WIDTH = 18
    CURRENT_YIELD_WIDTH = 29
    YTM_WIDTH = 10

    BONDS_TABLE_HEADER = (
        f"{'№':<{INDEX_WIDTH}}"
        f"{'Название':<{NAME_WIDTH}}"
        f"{'Рейтинг':<{RATING_WIDTH}}"
        f"{'Погашение':<{MATURITY_WIDTH}}"
        f"{'Номинал':<{NOMINAL_WIDTH}}"
        f"{'Аморт.':<{AMORTIZATION_WIDTH}}"
        f"{'Флоатер':<{FLOATER_WIDTH}}"
        f"{'Покупка':<{BUY_PRICE_WIDTH}}"
        f"{'Кол-во':<{QUANTITY_WIDTH}}"
        f"{'Куп./год':<{COUPONS_WIDTH}}"
        f"{'Купон (до/после)':<{COUPON_WIDTH}}"
        f"{'% портфеля':<{PORTFOLIO_WIDTH}}"
        f"{'Куп. доходность (до/после)':<{CURRENT_YIELD_WIDTH}}"
        f"{'YTM (до/после)':<{YTM_WIDTH}}"
    )

    def print_portfolio_info_from_json(self, json_str: str) -> None:
        """
        Разобрать JSON и вывести отчет.

        :param json_str: JSON-строка, полученная из BondService
        """
        data = json.loads(json_str)

        portfolio_info = self._parse_portfolio_info(data['portfolio_info'])
        bonds = [self._parse_bond_info(b) for b in data['bonds']]

        self._print_portfolio_info(portfolio_info)
        self._print_bonds_table(bonds, portfolio_info)

    def print_coupon_calendar_from_json(self, json_str: str) -> None:
        """
        Разобрать JSON и вывести подробный календарь купонных выплат.

        :param json_str: JSON-строка с данными купонного календаря
        """
        data = json.loads(json_str)
        current_date = date.fromisoformat(data['current_date'])

        for month_data in data['months']:
            month = self._parse_coupon_month(month_data)
            self._print_coupon_month(month, current_date)

    def print_coupon_months_from_json(self, json_str: str) -> None:
        """
        Разобрать JSON и вывести только месячную сводку купонных выплат.

        :param json_str: JSON-строка с данными купонного календаря
        """
        data = json.loads(json_str)
        current_date = date.fromisoformat(data['current_date'])

        for month_data in data['months']:
            month = self._parse_coupon_month(
                month_data,
                include_days=False,
            )
            self._print_coupon_month_summary(month, current_date)

        print()

    @staticmethod
    def save_to_file(
        json_str: str,
        directory: str = 'json_dumps',
        filename_prefix: str = 'portfolio',
    ) -> str:
        """
        Сохранить JSON-строку в файл с текущей датой и временем.

        :param json_str: JSON-строка с данными
        :param directory: папка для сохранения
        :param filename_prefix: префикс имени файла
        :return: путь к сохраненному файлу
        """
        os.makedirs(directory, exist_ok=True)

        timestamp = datetime.now().strftime('%Y-%m-%d_%H-%M-%S')
        filename = f'{filename_prefix}_{timestamp}.json'
        filepath = os.path.join(directory, filename)

        with open(filepath, 'w', encoding='utf-8') as file:
            file.write(json_str)

        return filepath

    @staticmethod
    def _is_current_month(month: CouponMonth, current_date: date) -> bool:
        """Проверить, является ли месяц текущим относительно даты календаря."""
        return month.year == current_date.year and month.month == current_date.month

    def _format_month_title(self, month: CouponMonth) -> str:
        """Отформатировать название месяца и год для вывода."""
        return f'{self.MONTH_NAMES[month.month - 1]} {month.year}'

    def _print_coupon_month_summary(self, month: CouponMonth, current_date: date) -> None:
        """Вывести сводку купонных выплат за один месяц."""
        month_title = self._format_month_title(month)

        summary = (f'{month_title:<20}'
                   f'({self._format_calendar_money(month.total_amount, sign=True)})')

        if self._is_current_month(month, current_date):
            paid_amount = month.paid_amount or MoneyAmount(Decimal(0), month.total_amount.currency)
            remaining_amount = month.remaining_amount or MoneyAmount(Decimal(0), month.total_amount.currency)

            summary += f' (выплачено: {self._format_calendar_money(paid_amount)}'

            if remaining_amount.amount > 0:
                summary += f', осталось: {self._format_calendar_money(remaining_amount)}'

            summary += ')'

        print(summary)

    def _print_coupon_month(self, month: CouponMonth, current_date: date) -> None:
        """Вывести информацию о купонных выплатах за месяц."""
        month_title = self._format_month_title(month)
        total_amount = month.total_amount

        print(
            f'{month_title:<20}'
            f'({self._format_calendar_money(total_amount, sign=True)})',
            end='',
        )

        if self._is_current_month(month, current_date):
            paid_amount = month.paid_amount or MoneyAmount(Decimal(0), month.total_amount.currency)
            remaining_amount = month.remaining_amount or MoneyAmount(Decimal(0), month.total_amount.currency)

            print(f' (выплачено: {self._format_calendar_money(paid_amount)}', end='')

            if remaining_amount.amount > 0:
                print(f', осталось: {self._format_calendar_money(remaining_amount)}', end='')

            print(')', end='')

        print()

        for day in month.days:
            label = day.date.strftime('%d.%m')

            if day.date == current_date:
                label += ' (СЕГОДНЯ)'

            print(label)

            for payment in day.payments:
                self._print_coupon_payment(payment)

        print()

    def _print_coupon_payment(self, payment: CouponPayment) -> None:
        """Вывести информацию об одной купонной выплате."""
        bond_name = payment.bond_name
        quantity = payment.quantity

        coupon_per_bond = self._format_calendar_money(payment.coupon_per_bond)
        total_amount = self._format_calendar_money(payment.total_amount)

        print(
            f'  {bond_name:<32}'
            f'{quantity:>5} x '
            f'{coupon_per_bond} = '
            f'{total_amount}',
        )

    @staticmethod
    def _format_calendar_number(value: Decimal) -> str:
        """Отформатировать сумму с пробелами между разрядами и двумя знаками."""
        return f'{value:,.2f}'.replace(',', ' ')

    @classmethod
    def _format_calendar_money(
        cls,
        money: MoneyAmount,
        sign: bool = False,
    ) -> str:
        """Отформатировать денежную сумму с валютой и необязательным знаком."""
        prefix = '+' if sign and money.amount >= 0 else ''
        currency_symbol = get_currency_symbol(money.currency)

        return f'{prefix}{cls._format_calendar_number(money.amount)} {currency_symbol}'

    @staticmethod
    def _format_money_amount(money: MoneyAmount) -> str:
        """Отформатировать денежную сумму в табличном формате."""
        return f'{money.amount:.2f} {get_currency_symbol(money.currency)}'

    @staticmethod
    def _format_percent(value: Decimal) -> str:
        """
        Отформатировать процент с явным знаком.

        :param value: значение в процентах
        :return: строка вида `+0.12%` или `-3.45%`
        """
        return f'{value:+.2f}%'

    @staticmethod
    def _format_decimal_ru(value: Decimal) -> str:
        """
        Отформатировать `Decimal` в российский формат.

        :param value: числовое значение
        :return: строка вида `1.234.567,89`
        """
        return f'{value:,.2f}'.replace(',', ' ').replace('.', ',').replace(' ', '.')

    def _format_portfolio_money(self, money: MoneyAmount) -> str:
        """Отформатировать сумму портфеля в российском формате."""
        return f'{self._format_decimal_ru(money.amount)} {get_currency_symbol(money.currency)}'

    def _colorize(self, text: str, color: str, width: int) -> str:
        """
        Раскрасить текст, сохранив выравнивание по ширине.

        :param text: исходный текст
        :param color: ANSI-код цвета
        :param width: ширина поля
        :return: отформатированная и раскрашенная строка
        """
        padded = f'{text:<{width}}'
        if not color:
            return padded
        return padded.replace(text, f'{color}{text}{self.COLOR_RESET}')

    def _format_maturity(self, maturity_date: date | None) -> str:
        """Отформатировать и раскрасить дату погашения в зависимости от года."""
        if maturity_date is None:
            return self._colorize('-', '', self.MATURITY_WIDTH)

        color = ''
        current_year = datetime.now().year
        if maturity_date.year == current_year:
            color = self.COLOR_LIGHT_YELLOW
        elif maturity_date.year == current_year + 1:
            color = self.COLOR_YELLOW

        return self._colorize(maturity_date.strftime('%d.%m.%Y'), color, self.MATURITY_WIDTH)

    @staticmethod
    def _bool_marker(value: bool) -> str:
        """Преобразовать булев флаг в символьный маркер."""
        return '+' if value else '-'

    def _format_buy_price(
        self,
        buy_price: MoneyAmount,
        nominal: MoneyAmount,
        buy_price_in_bond_currency: MoneyAmount | None = None,
    ) -> str:
        """Раскрасить цену покупки (зелёный — ниже номинала, красный — выше)."""
        color = ''
        text = self._format_money_amount(buy_price)
        comparison_val = None

        if buy_price_in_bond_currency is not None:
            text = f'{text} ({self._format_money_amount(buy_price_in_bond_currency)})'
            if buy_price_in_bond_currency.currency == nominal.currency:
                comparison_val = buy_price_in_bond_currency.amount
        elif buy_price.currency == nominal.currency:
            comparison_val = buy_price.amount

        if comparison_val is not None:
            if comparison_val < nominal.amount:
                color = self.COLOR_GREEN
            elif comparison_val > nominal.amount:
                color = self.COLOR_RED

        return self._colorize(text, color, self.BUY_PRICE_WIDTH)

    def _format_portfolio_percent(self, bond: BondInfo) -> str:
        """
        Раскрасить долю портфеля.

        Красный цвет применяется независимо к проценту облигации и проценту компании, если они > 5%.

        :param bond: информация об облигации
        :return: отформатированная строка для вывода
        """

        bond_text = f'{bond.portfolio_percent:.2f}%'
        bond_color = ''

        if bond.portfolio_percent > Decimal('5'):
            bond_color = self.COLOR_RED

        if bond_color:
            bond_text_colored = f'{bond_color}{bond_text}{self.COLOR_RESET}'
        else:
            bond_text_colored = bond_text

        if bond.company_portfolio_percent is not None:
            company_text = f'({bond.company_portfolio_percent:.2f}%)'
            company_color = ''

            if bond.company_portfolio_percent > Decimal('5'):
                company_color = self.COLOR_RED

            if company_color:
                company_text_colored = f'{company_color}{company_text}{self.COLOR_RESET}'
            else:
                company_text_colored = company_text

            combined_text = f'{bond_text_colored} {company_text_colored}'
            clean_len = len(bond_text) + len(company_text) + 1
        else:
            combined_text = bond_text_colored
            clean_len = len(bond_text)

        padding = ' ' * max(0, self.PORTFOLIO_WIDTH - clean_len)

        return f'{combined_text}{padding}'

    def _format_coupon_yield(self, bond: BondInfo, portfolio_yield: Decimal) -> str:
        """Раскрасить купонную доходность в сравнении с общей по портфелю."""
        current_yield_text = f'{bond.coupon_yield_before_tax:.2f}% / {bond.coupon_yield_after_tax:.2f}%'
        color = ''

        if bond.coupon_yield_before_tax > portfolio_yield:
            color = self.COLOR_GREEN
        elif bond.coupon_yield_before_tax < portfolio_yield:
            color = self.COLOR_RED

        return self._colorize(current_yield_text, color, self.CURRENT_YIELD_WIDTH)

    def _format_ytm(self, bond: BondInfo) -> str:
        """Отформатировать пару значений YTM (до/после НДФЛ)."""
        prefix = '~' if bond.floater else ''

        return (
            f'{prefix}{bond.yield_to_maturity_before_tax:.2f}% / '
            f'{prefix}{bond.yield_to_maturity_after_tax:.2f}%'
        )

    @staticmethod
    def _parse_money(data: dict[str, Any]) -> MoneyAmount:
        """Восстановить MoneyAmount из JSON-словаря."""
        return MoneyAmount(
            amount=Decimal(str(data['amount'])),
            currency=data['currency'],
        )

    @staticmethod
    def _parse_portfolio_info(data: dict[str, Any]) -> BondPortfolioInfo:
        """Восстановить DTO BondPortfolioInfo из словаря."""
        return BondPortfolioInfo(
            total_quantity=data['total_quantity'],
            total_invested=BondReport._parse_money(data['total_invested']),
            current_value=BondReport._parse_money(data['current_value']),
            change_percent=Decimal(str(data['change_percent'])),
            coupon_yield_before_tax=Decimal(str(data['coupon_yield_before_tax'])),
            coupon_yield_after_tax=Decimal(str(data['coupon_yield_after_tax'])),
            yield_to_maturity_before_tax=Decimal(str(data['yield_to_maturity_before_tax'])),
            yield_to_maturity_after_tax=Decimal(str(data['yield_to_maturity_after_tax'])),
            annual_income_before_tax=BondReport._parse_money(data['annual_income_before_tax']),
            annual_income_after_tax=BondReport._parse_money(data['annual_income_after_tax']),
            monthly_income_before_tax=BondReport._parse_money(data['monthly_income_before_tax']),
            monthly_income_after_tax=BondReport._parse_money(data['monthly_income_after_tax']),
        )

    @staticmethod
    def _parse_bond_info(data: dict[str, Any]) -> BondInfo:
        """Восстановить DTO BondInfo из словаря."""
        converted_price = data.get('buy_price_in_bond_currency')
        company_percent = data.get('company_portfolio_percent')

        return BondInfo(
            name=data['name'],
            rating=data['rating'],
            maturity_date=date.fromisoformat(data['maturity_date']) if data.get('maturity_date') else None,
            nominal=BondReport._parse_money(data['nominal']),
            amortization=data['amortization'],
            floater=data['floater'],
            buy_price=BondReport._parse_money(data['buy_price']),
            buy_price_in_bond_currency=(
                BondReport._parse_money(converted_price) if converted_price is not None else None
            ),
            quantity=data['quantity'],
            coupons_per_year=data['coupons_per_year'],
            next_coupon_before_tax=BondReport._parse_money(data['next_coupon_before_tax']),
            next_coupon_after_tax=BondReport._parse_money(data['next_coupon_after_tax']),
            portfolio_percent=Decimal(str(data['portfolio_percent'])),
            company_portfolio_percent=Decimal(str(company_percent)) if company_percent is not None else None,
            yield_to_maturity_before_tax=Decimal(str(data['yield_to_maturity_before_tax'])),
            yield_to_maturity_after_tax=Decimal(str(data['yield_to_maturity_after_tax'])),
            coupon_yield_before_tax=Decimal(str(data['coupon_yield_before_tax'])),
            coupon_yield_after_tax=Decimal(str(data['coupon_yield_after_tax'])),
        )

    def _print_portfolio_info(self, portfolio_info: BondPortfolioInfo) -> None:
        """
        Вывести сводную информацию по облигационному портфелю.

        :param portfolio_info: сводная информация по портфелю
        """
        difference = portfolio_info.current_value.amount - portfolio_info.total_invested.amount
        difference_sign = '+' if difference >= 0 else '-'
        currency_symbol = get_currency_symbol(portfolio_info.current_value.currency)
        difference_str = f'{difference_sign}{self._format_decimal_ru(abs(difference))} {currency_symbol}'

        change_color = ''
        if portfolio_info.change_percent > 0:
            change_color = self.COLOR_GREEN
        elif portfolio_info.change_percent < 0:
            change_color = self.COLOR_RED

        change_text = f'({self._format_percent(portfolio_info.change_percent)} | {difference_str})'
        colored_change = f'{change_color}{change_text}{self.COLOR_RESET}' if change_color else change_text

        print(f'Кол-во облигаций: {portfolio_info.total_quantity}')
        print(f'Вложено: {self._format_portfolio_money(portfolio_info.total_invested)}')
        print(
            f'Актуальная цена портфеля: {self._format_portfolio_money(portfolio_info.current_value)} '
            f'{colored_change}',
        )
        print(
            f'Купонная доходность (до/после): '
            f'{portfolio_info.coupon_yield_before_tax:.2f}% / '
            f'{portfolio_info.coupon_yield_after_tax:.2f}%',
        )
        print(
            f'Годовая прибыль (до/после): '
            f'{self._format_portfolio_money(portfolio_info.annual_income_before_tax)} / '
            f'{self._format_portfolio_money(portfolio_info.annual_income_after_tax)}',
        )
        print(
            f'Ежемесячная прибыль (до/после): '
            f'{self._format_portfolio_money(portfolio_info.monthly_income_before_tax)} / '
            f'{self._format_portfolio_money(portfolio_info.monthly_income_after_tax)}',
        )
        print()

    def _print_bonds_table(self, bonds: list[BondInfo], portfolio_info: BondPortfolioInfo) -> None:
        """
        Вывести облигации в виде таблицы.

        :param bonds: список облигаций
        :param portfolio_info: сводная информация по портфелю (для сравнения доходностей)
        """
        print(self.BONDS_TABLE_HEADER)
        print('-' * len(self.BONDS_TABLE_HEADER))

        portfolio_yield = portfolio_info.coupon_yield_before_tax

        for index, bond in enumerate(bonds, start=1):
            coupon = (
                f'{self._format_money_amount(bond.next_coupon_before_tax)} / '
                f'{self._format_money_amount(bond.next_coupon_after_tax)}'
            )
            nominal = self._format_money_amount(bond.nominal)

            maturity = self._format_maturity(bond.maturity_date)
            buy_price = self._format_buy_price(
                bond.buy_price,
                bond.nominal,
                bond.buy_price_in_bond_currency,
            )
            portfolio_percent = self._format_portfolio_percent(bond)
            coupon_yield = self._format_coupon_yield(bond, portfolio_yield)
            ytm = self._format_ytm(bond)

            print(
                f'{index:<{self.INDEX_WIDTH}}'
                f'{bond.name:<{self.NAME_WIDTH}.{self.NAME_WIDTH}}'
                f'{bond.rating:<{self.RATING_WIDTH}}'
                f'{maturity}'
                f'{nominal:<{self.NOMINAL_WIDTH}}'
                f'{self._bool_marker(bond.amortization):<{self.AMORTIZATION_WIDTH}}'
                f'{self._bool_marker(bond.floater):<{self.FLOATER_WIDTH}}'
                f'{buy_price}'
                f'{bond.quantity:<{self.QUANTITY_WIDTH}}'
                f'{bond.coupons_per_year:<{self.COUPONS_WIDTH}}'
                f'{coupon:<{self.COUPON_WIDTH}}'
                f'{portfolio_percent}'
                f'{coupon_yield}'
                f'{ytm:<{self.YTM_WIDTH}}',
            )
        print()

    @staticmethod
    def _parse_coupon_payment(data: dict[str, Any]) -> CouponPayment:
        """
        Восстановить DTO купонной выплаты из JSON-словаря.

        :param data: данные одной купонной выплаты
        :return: DTO купонной выплаты
        """
        return CouponPayment(
            bond_name=data['bond_name'],
            quantity=data['quantity'],
            coupon_per_bond=BondReport._parse_money(data['coupon_per_bond']),
            total_amount=BondReport._parse_money(data['total_amount']),
        )

    @classmethod
    def _parse_coupon_day(cls, data: dict[str, Any]) -> CouponDay:
        """
        Восстановить DTO дня с купонными выплатами из JSON-словаря.

        :param data: данные дня с купонными выплатами
        :return: DTO дня с купонными выплатами
        """
        return CouponDay(
            date=date.fromisoformat(data['date']),
            payments=[cls._parse_coupon_payment(payment) for payment in data['payments']],
        )

    @classmethod
    def _parse_coupon_month(
        cls,
        data: dict[str, Any],
        *,
        include_days: bool = True,
    ) -> CouponMonth:
        """
        Восстановить DTO месяца из JSON-словаря.

        :param data: данные месяца
        :param include_days: восстанавливать ли список дней и выплат
        :return: DTO месяца
        """
        return CouponMonth(
            year=data['year'],
            month=data['month'],
            total_amount=BondReport._parse_money(data['total_amount']),
            days=[cls._parse_coupon_day(day) for day in data['days']] if include_days else [],
            paid_amount=(BondReport._parse_money(data['paid_amount']) if 'paid_amount' in data else None),
            remaining_amount=(
                BondReport._parse_money(data['remaining_amount']) if 'remaining_amount' in data else None
            ),
        )
