import json
import os
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from bonds.mixins import get_currency_symbol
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

        for month_data in data['months']:
            month = self._parse_coupon_month(month_data)
            self._print_coupon_month(month)

    def print_coupon_months_from_json(self, json_str: str) -> None:
        """
        Разобрать JSON и вывести только месячную сводку купонных выплат.

        :param json_str: JSON-строка с данными купонного календаря
        """
        data = json.loads(json_str)

        for month_data in data['months']:
            month = self._parse_coupon_month(
                month_data,
                include_days=False,
            )
            self._print_coupon_month_summary(month)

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

    def _print_coupon_month_summary(self, month: CouponMonth) -> None:
        """Вывести сводку купонных выплат за один месяц."""
        month_title = f'{month.name} {month.year}'

        summary = (f'{month_title:<20}'
                   f'({self._format_calendar_amount(month.total_amount, sign=True)})')

        if month.is_current_month:
            paid_amount = month.paid_amount or Decimal(0)
            remaining_amount = month.remaining_amount or Decimal(0)

            summary += f' (выплачено: {self._format_calendar_number(paid_amount)} ₽'

            if remaining_amount > 0:
                summary += f', осталось: {self._format_calendar_number(remaining_amount)} ₽'

            summary += ')'

        print(summary)

    def _print_coupon_month(self, month: CouponMonth) -> None:
        """Вывести информацию о купонных выплатах за месяц."""
        month_title = f'{month.name} {month.year}'
        total_amount = month.total_amount

        print(
            f'{month_title:<20}'
            f'({self._format_calendar_amount(total_amount, sign=True)})',
            end='',
        )

        if month.is_current_month:
            paid_amount = month.paid_amount or Decimal(0)
            remaining_amount = month.remaining_amount or Decimal(0)

            print(f' (выплачено: {self._format_calendar_number(paid_amount)} ₽', end='')

            if remaining_amount > 0:
                print(f', осталось: {self._format_calendar_number(remaining_amount)} ₽', end='')

            print(')', end='')

        print()

        for day in month.days:
            label = day.label

            if day.is_today:
                label += ' (СЕГОДНЯ)'

            print(label)

            for payment in day.payments:
                self._print_coupon_payment(payment)

        print()

    def _print_coupon_payment(self, payment: CouponPayment) -> None:
        """Вывести информацию об одной купонной выплате."""
        bond_name = payment.bond_name
        quantity = payment.quantity

        coupon_per_bond = payment.coupon_per_bond
        total_amount = payment.total_amount
        currency_symbol = get_currency_symbol(payment.currency)

        print(
            f'  {bond_name:<32}'
            f'{quantity:>5} x '
            f'{self._format_calendar_number(coupon_per_bond)} {currency_symbol} = '
            f'{self._format_calendar_number(total_amount)} {currency_symbol}',
        )

    @staticmethod
    def _format_calendar_number(value: Decimal) -> str:
        """Отформатировать сумму с пробелами между разрядами и двумя знаками."""
        return f'{value:,.2f}'.replace(',', ' ')

    @classmethod
    def _format_calendar_amount(
        cls,
        value: Decimal,
        sign: bool = False,
        currency: str | None = 'rub',
    ) -> str:
        """Отформатировать денежную сумму с валютой и необязательным знаком."""
        prefix = '+' if sign and value >= 0 else ''
        currency_symbol = get_currency_symbol(currency)

        return f'{prefix}{cls._format_calendar_number(value)} {currency_symbol}'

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

    def _format_maturity(self, maturity_date: str) -> str:
        """Раскрасить дату погашения в зависимости от года."""
        color = ''
        if maturity_date and maturity_date != '-':
            maturity_dt = datetime.strptime(maturity_date, '%d.%m.%Y')
            current_year = datetime.now().year
            if maturity_dt.year == current_year:
                color = self.COLOR_LIGHT_YELLOW
            elif maturity_dt.year == current_year + 1:
                color = self.COLOR_YELLOW

        return self._colorize(maturity_date, color, self.MATURITY_WIDTH)

    def _format_buy_price(self, buy_price: str, nominal: str) -> str:
        """Раскрасить цену покупки (зелёный — ниже номинала, красный — выше)."""
        color = ''

        buy_val, buy_currency = self._parse_money_string(buy_price)
        nom_val, nom_currency = self._parse_money_string(nominal)
        comparison_val = None

        if buy_currency == nom_currency:
            comparison_val = buy_val
        else:
            _, separator, converted_part = buy_price.partition(' (')
            if separator and converted_part.endswith(')'):
                converted_val, converted_currency = self._parse_money_string(converted_part[:-1])
                if converted_currency == nom_currency:
                    comparison_val = converted_val

        if comparison_val is not None:
            if comparison_val < nom_val:
                color = self.COLOR_GREEN
            elif comparison_val > nom_val:
                color = self.COLOR_RED

        return self._colorize(buy_price, color, self.BUY_PRICE_WIDTH)

    @staticmethod
    def _parse_money_string(value: str) -> tuple[Decimal, str]:
        """
        Разобрать сумму с символом валюты на число и символ.

        Дополнительное значение в скобках, например `1046.86 ₽ (85.39 ¥)`, отбрасывается.

        :param value: строка вида `1000.00 ₽` или `1000.00 ₽ (100.00 ¥)`
        :return: число и символ валюты
        """
        main_part = value.split(' (', 1)[0]
        number_part, _, currency = main_part.rpartition(' ')

        return Decimal(number_part.replace(' ', '')), currency

    def _format_portfolio_percent(self, bond: BondInfo) -> str:
        """
        Раскрасить долю портфеля.

        Красный цвет применяется независимо к проценту облигации и проценту компании, если они > 5%.

        :param bond: информация об облигации
        :return: отформатированная строка для вывода
        """

        bond_text = bond.portfolio_percent
        bond_color = ''

        val = Decimal(bond_text.replace('%', '').replace(' ', ''))
        if val > 5.0:
            bond_color = self.COLOR_RED

        if bond_color:
            bond_text_colored = f'{bond_color}{bond_text}{self.COLOR_RESET}'
        else:
            bond_text_colored = bond_text

        if bond.company_portfolio_percent:
            company_text = f'({bond.company_portfolio_percent})'
            company_color = ''

            val = Decimal(bond.company_portfolio_percent.replace('%', '').replace(' ', ''))
            if val > 5.0:
                company_color = self.COLOR_RED

            if company_color:
                company_text_colored = f'{company_color}{company_text}{self.COLOR_RESET}'
            else:
                company_text_colored = company_text

            combined_text = f'{bond_text_colored} {company_text_colored}'
        else:
            combined_text = bond_text_colored

        clean_len = len(bond.portfolio_percent)
        if bond.company_portfolio_percent:
            clean_len += len(bond.company_portfolio_percent) + 3

        padding = ' ' * max(0, self.PORTFOLIO_WIDTH - clean_len)

        return f'{combined_text}{padding}'

    def _format_coupon_yield(self, bond: BondInfo, portfolio_yield: Decimal) -> str:
        """Раскрасить купонную доходность в сравнении с общей по портфелю."""
        current_yield_text = f'{bond.coupon_yield_before_tax} / {bond.coupon_yield_after_tax}'
        color = ''

        bond_yield_str = bond.coupon_yield_before_tax.split('%')[0].strip()
        bond_yield_val = Decimal(bond_yield_str)

        if bond_yield_val > portfolio_yield:
            color = self.COLOR_GREEN
        elif bond_yield_val < portfolio_yield:
            color = self.COLOR_RED

        return self._colorize(current_yield_text, color, self.CURRENT_YIELD_WIDTH)

    @staticmethod
    def _parse_portfolio_info(data: dict[str, Any]) -> BondPortfolioInfo:
        """Восстановить DTO BondPortfolioInfo из словаря."""
        return BondPortfolioInfo(
            total_quantity=data['total_quantity'],
            total_invested=Decimal(str(data['total_invested'])),
            current_value=Decimal(str(data['current_value'])),
            change_percent=Decimal(str(data['change_percent'])),
            coupon_yield_before_tax=Decimal(str(data['coupon_yield_before_tax'])),
            coupon_yield_after_tax=Decimal(str(data['coupon_yield_after_tax'])),
            yield_to_maturity_before_tax=Decimal(str(data['yield_to_maturity_before_tax'])),
            yield_to_maturity_after_tax=Decimal(str(data['yield_to_maturity_after_tax'])),
            annual_income_before_tax=Decimal(str(data['annual_income_before_tax'])),
            annual_income_after_tax=Decimal(str(data['annual_income_after_tax'])),
            monthly_income_before_tax=Decimal(str(data['monthly_income_before_tax'])),
            monthly_income_after_tax=Decimal(str(data['monthly_income_after_tax'])),
        )

    @staticmethod
    def _parse_bond_info(data: dict[str, Any]) -> BondInfo:
        """Восстановить DTO BondInfo из словаря."""
        return BondInfo(
            name=data['name'],
            rating=data['rating'],
            maturity_date=data['maturity_date'],
            nominal=data['nominal'],
            amortization=data['amortization'],
            floater=data['floater'],
            buy_price=data['buy_price'],
            quantity=data['quantity'],
            coupons_per_year=data['coupons_per_year'],
            next_coupon_before_tax=data['next_coupon_before_tax'],
            next_coupon_after_tax=data['next_coupon_after_tax'],
            portfolio_percent=data['portfolio_percent'],
            company_portfolio_percent=data.get('company_portfolio_percent'),
            yield_to_maturity=data['yield_to_maturity'],
            coupon_yield_before_tax=data['coupon_yield_before_tax'],
            coupon_yield_after_tax=data['coupon_yield_after_tax'],
        )

    def _print_portfolio_info(self, portfolio_info: BondPortfolioInfo) -> None:
        """
        Вывести сводную информацию по облигационному портфелю.

        :param portfolio_info: сводная информация по портфелю
        """
        difference = portfolio_info.current_value - portfolio_info.total_invested
        difference_sign = '+' if difference >= 0 else '-'
        difference_str = f'{difference_sign}{self._format_decimal_ru(abs(difference))} ₽'

        change_color = ''
        if portfolio_info.change_percent > 0:
            change_color = self.COLOR_GREEN
        elif portfolio_info.change_percent < 0:
            change_color = self.COLOR_RED

        change_text = f'({self._format_percent(portfolio_info.change_percent)} | {difference_str})'
        colored_change = f'{change_color}{change_text}{self.COLOR_RESET}' if change_color else change_text

        print(f'Кол-во облигаций: {portfolio_info.total_quantity}')
        print(f'Вложено: {self._format_decimal_ru(portfolio_info.total_invested)} ₽')
        print(
            f'Актуальная цена портфеля: {self._format_decimal_ru(portfolio_info.current_value)} ₽ '
            f'{colored_change}',
        )
        print(
            f'Купонная доходность (до/после): '
            f'{portfolio_info.coupon_yield_before_tax:.2f}% / '
            f'{portfolio_info.coupon_yield_after_tax:.2f}%',
        )
        print(
            f'Годовая прибыль (до/после): '
            f'{self._format_decimal_ru(portfolio_info.annual_income_before_tax)} ₽ / '
            f'{self._format_decimal_ru(portfolio_info.annual_income_after_tax)} ₽',
        )
        print(
            f'Ежемесячная прибыль (до/после): '
            f'{self._format_decimal_ru(portfolio_info.monthly_income_before_tax)} ₽ / '
            f'{self._format_decimal_ru(portfolio_info.monthly_income_after_tax)} ₽',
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
            coupon = f'{bond.next_coupon_before_tax} / {bond.next_coupon_after_tax}'

            maturity = self._format_maturity(bond.maturity_date)
            buy_price = self._format_buy_price(bond.buy_price, bond.nominal)
            portfolio_percent = self._format_portfolio_percent(bond)
            coupon_yield = self._format_coupon_yield(bond, portfolio_yield)

            print(
                f'{index:<{self.INDEX_WIDTH}}'
                f'{bond.name:<{self.NAME_WIDTH}.{self.NAME_WIDTH}}'
                f'{bond.rating:<{self.RATING_WIDTH}}'
                f'{maturity}'
                f'{bond.nominal:<{self.NOMINAL_WIDTH}}'
                f'{bond.amortization:<{self.AMORTIZATION_WIDTH}}'
                f'{bond.floater:<{self.FLOATER_WIDTH}}'
                f'{buy_price}'
                f'{bond.quantity:<{self.QUANTITY_WIDTH}}'
                f'{bond.coupons_per_year:<{self.COUPONS_WIDTH}}'
                f'{coupon:<{self.COUPON_WIDTH}}'
                f'{portfolio_percent}'
                f'{coupon_yield}'
                f'{bond.yield_to_maturity:<{self.YTM_WIDTH}}',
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
            coupon_per_bond=Decimal(str(data['coupon_per_bond'])),
            total_amount=Decimal(str(data['total_amount'])),
            currency=data.get('currency', 'rub'),
        )

    @classmethod
    def _parse_coupon_day(cls, data: dict[str, Any]) -> CouponDay:
        """
        Восстановить DTO дня купонных выплат из JSON-словаря.

        :param data: данные дня с купонными выплатами
        :return: DTO дня купонных выплат
        """
        return CouponDay(
            date=date.fromisoformat(data['date']),
            label=data['label'],
            is_today=data['is_today'],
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
            name=data['name'],
            is_current_month=data['is_current_month'],
            total_amount=Decimal(str(data['total_amount'])),
            days=[cls._parse_coupon_day(day) for day in data['days']] if include_days else [],
            paid_amount=Decimal(str(data['paid_amount'])) if 'paid_amount' in data else None,
            remaining_amount=Decimal(str(data['remaining_amount'])) if 'remaining_amount' in data else None,
        )
