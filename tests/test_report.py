import json
import os
from datetime import date
from decimal import Decimal

import pytest
from freezegun import freeze_time

from bonds.report import BondReport
from bonds.schemas import CouponDay, CouponMonth, CouponPayment, MoneyAmount
from tests.conftest import fake


class TestFormatBuyPrice:
    """Тесты раскраски цены покупки."""
    def test_below_nominal_is_green(self, make_report, make_money_amount):
        """Цена ниже номинала раскрашивается в зелёный."""
        result = make_report._format_buy_price(
            make_money_amount(Decimal('900')),
            make_money_amount(Decimal('1000')),
        )

        assert BondReport.COLOR_GREEN in result
        assert '900.00 ₽' in result

    def test_above_nominal_is_red(self, make_report, make_money_amount):
        """Цена выше номинала раскрашивается в красный."""
        result = make_report._format_buy_price(
            make_money_amount(Decimal('1100')),
            make_money_amount(Decimal('1000')),
        )

        assert BondReport.COLOR_RED in result

    def test_converted_price_below_nominal_is_green(self, make_report, make_money_amount):
        """Цена в валюте бумаги ниже номинала раскрашивается в зелёный."""
        result = make_report._format_buy_price(
            make_money_amount(Decimal('1047'), 'rub'),
            make_money_amount(Decimal('100'), 'cny'),
            make_money_amount(Decimal('87.25'), 'cny'),
        )

        assert BondReport.COLOR_GREEN in result
        assert '1047.00 ₽ (87.25 ¥)' in result

    def test_converted_price_above_nominal_is_red(self, make_report, make_money_amount):
        """Цена в валюте бумаги выше номинала раскрашивается в красный."""
        result = make_report._format_buy_price(
            make_money_amount(Decimal('1200'), 'rub'),
            make_money_amount(Decimal('100'), 'cny'),
            make_money_amount(Decimal('120'), 'cny'),
        )

        assert BondReport.COLOR_RED in result

    def test_different_currencies_without_conversion_not_colored(self, make_report, make_money_amount):
        """Цена в рублях и номинал в юанях без пересчёта не сравниваются."""
        result = make_report._format_buy_price(
            make_money_amount(Decimal('1047'), 'rub'),
            make_money_amount(Decimal('100'), 'cny'),
        )

        assert BondReport.COLOR_GREEN not in result
        assert BondReport.COLOR_RED not in result
        assert '1047.00 ₽' in result

    def test_equal_price_is_not_colored(self, make_report, make_money_amount):
        """Цена, равная номиналу в рублях, не раскрашивается."""
        result = make_report._format_buy_price(
            make_money_amount(Decimal('1000'), 'rub'),
            make_money_amount(Decimal('1000'), 'rub'),
        )

        assert BondReport.COLOR_GREEN not in result
        assert BondReport.COLOR_RED not in result

    def test_converted_price_equal_to_nominal_is_not_colored(self, make_report, make_money_amount):
        """Пересчитанная цена, равная номиналу в валюте бумаги, не раскрашивается."""
        result = make_report._format_buy_price(
            make_money_amount(Decimal('1200'), 'rub'),
            make_money_amount(Decimal('100'), 'cny'),
            make_money_amount(Decimal('100'), 'cny'),
        )

        assert BondReport.COLOR_GREEN not in result
        assert BondReport.COLOR_RED not in result


class TestFormatCouponYield:
    """Тесты раскраски купонной доходности."""
    def test_above_portfolio_yield_is_green(self, make_report, make_bond_info) -> None:
        """Доходность выше портфельной раскрашивается в зелёный."""
        bond = make_bond_info(
            coupon_yield_before_tax=Decimal('10.00'),
            coupon_yield_after_tax=Decimal('8.70'),
        )

        result = make_report._format_coupon_yield(bond, Decimal('8.00'))

        assert BondReport.COLOR_GREEN in result
        assert '10.00% / 8.70%' in result

    def test_below_portfolio_yield_is_red(self, make_report, make_bond_info) -> None:
        """Доходность ниже портфельной раскрашивается в красный."""
        bond = make_bond_info(
            coupon_yield_before_tax=Decimal('10.00'),
            coupon_yield_after_tax=Decimal('8.70'),
        )

        result = make_report._format_coupon_yield(bond, Decimal('12.00'))

        assert BondReport.COLOR_RED in result

    def test_equal_portfolio_yield_is_not_colored(self, make_report, make_bond_info) -> None:
        """Равная портфельной доходность не раскрашивается."""
        bond = make_bond_info(
            coupon_yield_before_tax=Decimal('10.00'),
            coupon_yield_after_tax=Decimal('8.70'),
        )

        result = make_report._format_coupon_yield(bond, Decimal('10.00'))

        assert BondReport.COLOR_GREEN not in result
        assert BondReport.COLOR_RED not in result


class TestFormatMaturity:
    """Тесты раскраски даты погашения."""
    @freeze_time('2025-05-20')
    def test_current_year_is_light_yellow(self):
        """Если погашение в текущем году — светло-жёлтый цвет."""
        result = BondReport()._format_maturity(date(2025, 11, 10))

        assert BondReport.COLOR_LIGHT_YELLOW in result
        assert '10.11.2025' in result

    @freeze_time('2025-05-20')
    def test_next_year_is_yellow(self):
        """Если погашение в следующем году — тёмно-жёлтый цвет."""
        result = BondReport()._format_maturity(date(2026, 11, 10))

        assert BondReport.COLOR_YELLOW in result
        assert '10.11.2026' in result

    def test_none_maturity_is_dash(self):
        """При отсутствии даты погашения выводится дефис без цвета."""
        result = BondReport()._format_maturity(None)

        assert '-' in result
        assert BondReport.COLOR_YELLOW not in result
        assert BondReport.COLOR_LIGHT_YELLOW not in result


class TestFormatPortfolioPercent:
    """Тесты раскраски доли портфеля."""
    def test_bond_above_5_red(self, make_bond_info):
        """Если доля облигации больше 5% — она раскрашивается в красный."""
        bond = make_bond_info(portfolio_percent=Decimal('7.00'), company_portfolio_percent=None)
        result = BondReport()._format_portfolio_percent(bond)

        assert BondReport.COLOR_RED in result

    def test_company_above_5_red_bond_normal(self, make_bond_info):
        """Если доля компании больше 5%, а облигации — меньше, краснеет только значение в скобках."""
        bond = make_bond_info(
            portfolio_percent=Decimal('2.00'),
            company_portfolio_percent=Decimal('6.00'),
        )
        result = BondReport()._format_portfolio_percent(bond)

        # Проверяем, что красный применяется только к скобкам
        assert BondReport.COLOR_RED in result
        assert f'{BondReport.COLOR_RED}(6.00%){BondReport.COLOR_RESET}' in result

    def test_exactly_5_percent_is_not_red(self, make_bond_info):
        """Ровно 5% не раскрашивается в красный."""
        bond = make_bond_info(portfolio_percent=Decimal('5.00'), company_portfolio_percent=None)
        result = BondReport()._format_portfolio_percent(bond)

        assert BondReport.COLOR_RED not in result
        assert '5.00%' in result


class TestPrintPortfolioInfo:
    """Тесты вывода сводной информации по портфелю."""
    def test_green_when_profit(self, capsys, make_portfolio_info) -> None:
        """Если изменение стоимости положительное, оно выводится зелёным."""
        portfolio = make_portfolio_info(change_percent=Decimal('5.00'))

        report = BondReport()
        report._print_portfolio_info(portfolio)

        captured = capsys.readouterr()

        assert BondReport.COLOR_GREEN in captured.out
        assert '+5.00%' in captured.out

    def test_red_when_loss(self, capsys, make_portfolio_info) -> None:
        """Если изменение отрицательное, оно выводится красным."""
        portfolio = make_portfolio_info(change_percent=Decimal('-2.10'))

        report = BondReport()
        report._print_portfolio_info(portfolio)

        captured = capsys.readouterr()

        assert BondReport.COLOR_RED in captured.out
        assert '-2.10%' in captured.out


class TestPrintFromJson:
    """Тесты парсинга JSON и вывода отчета."""
    def test_parses_and_calls_print_methods(self, make_report, portfolio_json_str, capsys) -> None:
        """Метод должен распарсить JSON и вызвать методы вывода."""
        report = make_report
        report.print_portfolio_info_from_json(portfolio_json_str)

        captured = capsys.readouterr()

        assert 'Кол-во облигаций: 17' in captured.out
        assert 'ОФЗ 26254' in captured.out
        assert 'Полипласт П02-БО-08' in captured.out
        assert '100.00 ¥' in captured.out
        assert '1046.86 ₽ (85.36 ¥)' in captured.out


class TestParseMethods:
    """Тесты восстановления DTO из словарей."""
    def test_parse_portfolio_info_restores_decimals(self, make_report) -> None:
        """Проверяем, что Decimal и MoneyAmount восстанавливаются из JSON с точностью."""

        invested_val = round(fake.pyfloat(min_value=1000, max_value=1000000), 2)

        def money(amount: float) -> dict:
            return {'amount': amount, 'currency': 'rub'}

        data = {
            'total_quantity': fake.random_int(min=1, max=100),
            'total_invested': money(invested_val),
            'current_value': money(invested_val * 1.1),
            'change_percent': fake.pyfloat(min_value=-50, max_value=50, right_digits=2),
            'coupon_yield_before_tax': fake.pyfloat(min_value=0, max_value=30, right_digits=2),
            'coupon_yield_after_tax': fake.pyfloat(min_value=0, max_value=30, right_digits=2),
            'yield_to_maturity_before_tax': fake.pyfloat(min_value=0, max_value=30, right_digits=2),
            'yield_to_maturity_after_tax': fake.pyfloat(min_value=0, max_value=30, right_digits=2),
            'annual_income_before_tax': money(fake.pyfloat(min_value=1000, max_value=100000, right_digits=2)),
            'annual_income_after_tax': money(fake.pyfloat(min_value=1000, max_value=100000, right_digits=2)),
            'monthly_income_before_tax': money(fake.pyfloat(min_value=100, max_value=10000, right_digits=2)),
            'monthly_income_after_tax': money(fake.pyfloat(min_value=100, max_value=10000, right_digits=2)),
        }

        result = make_report._parse_portfolio_info(data)

        assert isinstance(result.total_invested, MoneyAmount)
        assert isinstance(result.change_percent, Decimal)
        assert isinstance(result.annual_income_before_tax, MoneyAmount)

        assert result.total_invested == MoneyAmount(Decimal(str(invested_val)), 'rub')


class TestSaveToFile:
    """Тесты сохранения JSON в файл."""
    def test_saves_file_and_returns_path(self, make_report, tmp_path) -> None:
        """Проверяем, что файл создается и путь возвращается корректно."""
        json_str = '{"test": 123}'
        directory = tmp_path / 'json_dumps'

        filepath = make_report.save_to_file(json_str, directory=str(directory))

        assert os.path.exists(filepath)
        assert 'portfolio_' in filepath
        assert filepath.endswith('.json')

        with open(filepath, 'r', encoding='utf-8') as f:
            assert f.read() == json_str


class TestPrintCouponCalendarFromJson:
    """Тесты вывода купонного календаря."""
    def test_prints_months_days_and_payments(
        self,
        make_report,
        coupon_calendar_json_str,
        capsys,
    ) -> None:
        """Проверяет вывод месяцев, дат и выплат по облигациям."""
        make_report.print_coupon_calendar_from_json(coupon_calendar_json_str)

        output = capsys.readouterr().out

        assert 'НОЯБРЬ 2026' in output
        assert '19.11 (СЕГОДНЯ)' in output
        assert 'Легенда БО 002P-07' in output
        assert 'Селигдар 001Р-02' in output
        assert '37 x 13.59 ₽ = 502.83 ₽' in output
        assert '22 x 17.17 ₽ = 377.74 ₽' in output
        assert '04.12' in output

    @freeze_time('2030-01-01')
    def test_today_marker_uses_json_current_date_not_system_date(
        self,
        make_report,
        coupon_calendar_json_str,
        capsys,
    ) -> None:
        """Пометка (СЕГОДНЯ) ставится по current_date из JSON, а не по системной дате."""
        make_report.print_coupon_calendar_from_json(coupon_calendar_json_str)

        output = capsys.readouterr().out

        assert '19.11 (СЕГОДНЯ)' in output
        assert '25.11 (СЕГОДНЯ)' not in output


class TestPrintCouponMonthsFromJson:
    """Тесты вывода сводки по месяцам."""
    def test_prints_all_months(
        self,
        make_report,
        coupon_calendar_json_str,
        capsys,
    ) -> None:
        """Проверяет вывод сумм выплат по всем месяцам."""
        make_report.print_coupon_months_from_json(coupon_calendar_json_str)

        output = capsys.readouterr().out

        assert 'НОЯБРЬ 2026' in output
        assert 'ДЕКАБРЬ 2026' in output
        assert '+21 264.19 ₽' in output
        assert '+26 155.56 ₽' in output
        assert 'выплачено: 13 989.92 ₽' in output
        assert 'осталось: 7 274.27 ₽' in output


class TestParseCouponPayment:
    """Тесты парсинга выплаты по облигации."""
    def test_parses_coupon_payment(
        self,
        make_report,
        coupon_calendar_json_str,
    ) -> None:
        """Проверяет преобразование данных выплаты в CouponPayment."""
        data = json.loads(coupon_calendar_json_str)
        payment_data = data['months'][0]['days'][0]['payments'][0]

        result = make_report._parse_coupon_payment(payment_data)

        assert result.bond_name == 'Легенда БО 002P-07'
        assert result.quantity == 37
        assert result.coupon_per_bond == MoneyAmount(Decimal('13.59'), 'rub')
        assert result.total_amount == MoneyAmount(Decimal('502.83'), 'rub')

    def test_parses_coupon_payment_currency(self, make_report) -> None:
        """Валюта выплаты восстанавливается из JSON."""
        data = {
            'bond_name': 'Полипласт П02-БО-08',
            'quantity': 7,
            'coupon_per_bond': {
                'amount': 1.0,
                'currency': 'cny'
            },
            'total_amount': {
                'amount': 7.0,
                'currency': 'cny'
            },
        }

        result = make_report._parse_coupon_payment(data)

        assert result.coupon_per_bond.currency == 'cny'
        assert result.total_amount.currency == 'cny'


class TestParseCouponDay:
    """Тесты парсинга дня купонного календаря."""
    def test_parses_coupon_day(
        self,
        make_report,
        coupon_calendar_json_str,
    ) -> None:
        """Проверяет преобразование данных дня в CouponDay."""
        data = json.loads(coupon_calendar_json_str)
        day_data = data['months'][0]['days'][0]

        result = make_report._parse_coupon_day(day_data)

        assert result.date == date(2026, 11, 19)
        assert len(result.payments) == 2
        assert result.payments[0].bond_name == 'Легенда БО 002P-07'
        assert result.payments[1].bond_name == 'Селигдар 001Р-02'

    def test_parses_day_without_payments(
        self,
        make_report,
        coupon_calendar_json_str,
    ) -> None:
        """Проверяет парсинг дня без выплат."""
        data = json.loads(coupon_calendar_json_str)
        day_data = data['months'][0]['days'][1]

        result = make_report._parse_coupon_day(day_data)

        assert result.date == date(2026, 11, 25)
        assert result.payments == []


class TestParseCouponMonth:
    """Тесты парсинга месяца купонного календаря."""
    def test_parses_coupon_month(
        self,
        make_report,
        coupon_calendar_json_str,
    ) -> None:
        """Проверяет преобразование данных месяца в CouponMonth."""
        data = json.loads(coupon_calendar_json_str)
        month_data = data['months'][0]

        result = make_report._parse_coupon_month(month_data)

        assert result.year == 2026
        assert result.month == 11
        assert result.total_amount == MoneyAmount(Decimal('21264.19'), 'rub')
        assert result.paid_amount == MoneyAmount(Decimal('13989.92'), 'rub')
        assert result.remaining_amount == MoneyAmount(Decimal('7274.27'), 'rub')
        assert len(result.days) == 2

    def test_parses_coupon_month_without_days(
        self,
        make_report,
        coupon_calendar_json_str,
    ) -> None:
        """Проверяет парсинг месяца без обработки дней."""
        data = json.loads(coupon_calendar_json_str)
        month_data = data['months'][0]

        result = make_report._parse_coupon_month(
            month_data,
            include_days=False,
        )

        assert result.year == 2026
        assert result.month == 11
        assert result.total_amount == MoneyAmount(Decimal('21264.19'), 'rub')
        assert result.days == []

    def test_parses_month_without_payment_summary(
        self,
        make_report,
        coupon_calendar_json_str,
    ) -> None:
        """Проверяет парсинг месяца без сумм выплаченного и оставшегося."""
        data = json.loads(coupon_calendar_json_str)
        month_data = data['months'][1]

        result = make_report._parse_coupon_month(month_data)

        assert result.year == 2026
        assert result.month == 12
        assert result.total_amount == MoneyAmount(Decimal('26155.56'), 'rub')
        assert result.paid_amount is None
        assert result.remaining_amount is None
        assert len(result.days) == 1


class TestPrintCouponPayment:
    """Тесты вывода одной купонной выплаты."""
    def test_prints_cny_symbol(self, make_report, capsys) -> None:
        """Купонная выплата в юанях выводится с символом ¥."""
        payment = CouponPayment(
            bond_name='Полипласт П02-БО-08',
            quantity=7,
            coupon_per_bond=MoneyAmount(Decimal('1.00'), 'cny'),
            total_amount=MoneyAmount(Decimal('7.00'), 'cny'),
        )

        make_report._print_coupon_payment(payment)

        output = capsys.readouterr().out
        assert '7 x 1.00 ¥ = 7.00 ¥' in output


class TestCouponMonthFormatting:
    """Тесты форматирования названий месяцев и подписей дней."""
    @pytest.mark.parametrize(
        ('month', 'expected'),
        [
            (1, 'ЯНВАРЬ'),
            (2, 'ФЕВРАЛЬ'),
            (3, 'МАРТ'),
            (4, 'АПРЕЛЬ'),
            (5, 'МАЙ'),
            (6, 'ИЮНЬ'),
            (7, 'ИЮЛЬ'),
            (8, 'АВГУСТ'),
            (9, 'СЕНТЯБРЬ'),
            (10, 'ОКТЯБРЬ'),
            (11, 'НОЯБРЬ'),
            (12, 'ДЕКАБРЬ'),
        ],
    )
    def test_formats_all_month_names(self, month: int, expected: str) -> None:
        """Отчёт умеет формировать название любого месяца."""
        coupon_month = CouponMonth(
            year=2026,
            month=month,
            total_amount=MoneyAmount(Decimal('0'), 'rub'),
            days=[],
        )

        assert BondReport()._format_month_title(coupon_month) == f'{expected} 2026'

    def test_formats_day_label_and_today_marker(self, make_report, capsys) -> None:
        """Подпись дня формируется из даты, а пометка сегодняшнего дня — из current_date."""
        day = CouponDay(date=date(2026, 1, 5), payments=[])
        month = CouponMonth(
            year=2026,
            month=1,
            total_amount=MoneyAmount(Decimal('100'), 'rub'),
            days=[day],
        )

        make_report._print_coupon_month(month, date(2026, 1, 5))

        output = capsys.readouterr().out
        assert 'ЯНВАРЬ 2026' in output
        assert '05.01 (СЕГОДНЯ)' in output

    def test_non_current_month_has_no_paid_summary(self, make_report, capsys) -> None:
        """Для нетекущего месяца не выводятся выплачено/осталось."""
        month = CouponMonth(
            year=2026,
            month=12,
            total_amount=MoneyAmount(Decimal('100'), 'rub'),
            days=[],
        )

        make_report._print_coupon_month(month, date(2026, 11, 19))

        output = capsys.readouterr().out
        assert 'выплачено' not in output
        assert 'осталось' not in output

    def test_current_month_without_amounts_uses_zeros(self, make_report, capsys) -> None:
        """Если суммы выплат не заданы, текущий месяц показывает нули без остатка."""
        month = CouponMonth(
            year=2026,
            month=11,
            total_amount=MoneyAmount(Decimal('100'), 'rub'),
            days=[],
            paid_amount=None,
            remaining_amount=None,
        )

        make_report._print_coupon_month_summary(month, date(2026, 11, 19))
        summary_output = capsys.readouterr().out

        assert 'выплачено: 0.00 ₽' in summary_output
        assert 'осталось:' not in summary_output

        make_report._print_coupon_month(month, date(2026, 11, 19))
        detailed_output = capsys.readouterr().out

        assert 'выплачено: 0.00 ₽' in detailed_output
        assert 'осталось:' not in detailed_output


class TestPrintCouponMonthSummary:
    """Тесты краткого вывода сводки купонных выплат."""
    @pytest.mark.parametrize(
        ('remaining_amount', 'should_show_remaining'),
        [
            (Decimal('-50.00'), False),
            (Decimal('0.00'), False),
            (Decimal('200.00'), True),
        ],
    )
    def test_prints_remaining_amount_correctly(
        self,
        capsys,
        make_coupon_month,
        remaining_amount: Decimal,
        should_show_remaining: bool,
    ) -> None:
        """Остаток отображается только при положительном значении."""
        month = make_coupon_month(remaining_amount)

        BondReport()._print_coupon_month_summary(month, date(2026, 11, 19))

        output = capsys.readouterr().out

        assert 'НОЯБРЬ 2026' in output
        assert '+1 000.00 ₽' in output
        assert 'выплачено: 800.00 ₽' in output

        if should_show_remaining:
            assert 'осталось: 200.00 ₽' in output
        else:
            assert 'осталось:' not in output


class TestPrintCouponMonth:
    """Тесты подробного вывода купонных выплат за месяц."""
    @pytest.mark.parametrize(
        ('remaining_amount', 'should_show_remaining'),
        [
            (Decimal('-50.00'), False),
            (Decimal('0.00'), False),
            (Decimal('200.00'), True),
        ],
    )
    def test_prints_remaining_amount_correctly(
        self,
        capsys,
        make_coupon_month,
        remaining_amount: Decimal,
        should_show_remaining: bool,
    ) -> None:
        """Остаток отображается только при положительном значении."""
        month = make_coupon_month(remaining_amount)

        BondReport()._print_coupon_month(month, date(2026, 11, 19))

        output = capsys.readouterr().out

        assert 'НОЯБРЬ 2026' in output
        assert '+1 000.00 ₽' in output
        assert 'выплачено: 800.00 ₽' in output

        if should_show_remaining:
            assert 'осталось: 200.00 ₽' in output
        else:
            assert 'осталось:' not in output
