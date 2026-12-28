
"""Unit tests for FinSight financial metrics."""

from datetime import date
from decimal import Decimal

import pytest

from finsight.analytics.financial_metrics import FinancialMetrics
from finsight.models.transaction import (
    PaymentMethod,
    Transaction,
    TransactionType,
)


@pytest.fixture
def transactions():
    """Create realistic financial transactions."""

    common = {
        "merchant": "Shoprite",
        "currency": "ZAR",
        "payment_method": PaymentMethod.CARD,
    }

    return [
        Transaction(
            transaction_date=date(2026, 12, 1),
            description="Monthly salary",
            category="Salary",
            transaction_type=TransactionType.INCOME,
            amount=Decimal("15000.00"),
            **common,
        ),
        Transaction(
            transaction_date=date(2026, 12, 5),
            description="Groceries",
            category="Groceries",
            transaction_type=TransactionType.EXPENSE,
            amount=Decimal("1200.00"),
            **common,
        ),
        Transaction(
            transaction_date=date(2026, 12, 10),
            description="Transport",
            category="Transport",
            transaction_type=TransactionType.EXPENSE,
            amount=Decimal("800.00"),
            **common,
        ),
        Transaction(
            transaction_date=date(2026, 11, 1),
            description="November salary",
            category="Salary",
            transaction_type=TransactionType.INCOME,
            amount=Decimal("14000.00"),
            **common,
        ),
    ]


def test_calculate_total_income(transactions):
    metrics = FinancialMetrics(transactions)

    assert metrics.calculate_totals()["total_income"] == Decimal("29000.00")


def test_calculate_total_expenses(transactions):
    metrics = FinancialMetrics(transactions)

    assert metrics.calculate_totals()["total_expenses"] == Decimal("2000.00")


def test_calculate_net_cash_flow(transactions):
    metrics = FinancialMetrics(transactions)

    assert metrics.calculate_totals()["net_cash_flow"] == Decimal("27000.00")


def test_calculate_transaction_count(transactions):
    metrics = FinancialMetrics(transactions)

    assert metrics.calculate_totals()["transaction_count"] == 4


def test_calculate_monthly_summary(transactions):
    metrics = FinancialMetrics(transactions)

    summary = metrics.calculate_monthly_summary(year=2026)

    assert len(summary) == 2
    assert summary[0]["month"] == 11
    assert summary[0]["income"] == Decimal("14000.00")
    assert summary[1]["month"] == 12
    assert summary[1]["expenses"] == Decimal("2000.00")


def test_monthly_summary_filters_by_year(transactions):
    metrics = FinancialMetrics(transactions)

    summary = metrics.calculate_monthly_summary(year=2025)

    assert summary == []


def test_calculate_category_breakdown(transactions):
    metrics = FinancialMetrics(transactions)

    breakdown = metrics.calculate_category_breakdown()

    assert breakdown == {
        "Groceries": Decimal("1200.00"),
        "Transport": Decimal("800.00"),
    }


def test_calculate_average_transaction(transactions):
    metrics = FinancialMetrics(transactions)

    assert metrics.calculate_average_transaction() == Decimal("7750.00")


def test_empty_transactions_return_zero_metrics():
    metrics = FinancialMetrics([])

    totals = metrics.calculate_totals()

    assert totals["total_income"] == Decimal("0.00")
    assert totals["total_expenses"] == Decimal("0.00")
    assert totals["net_cash_flow"] == Decimal("0.00")
    assert totals["transaction_count"] == 0
    assert metrics.calculate_category_breakdown() == {}
    assert metrics.calculate_average_transaction() == Decimal("0.00")
    assert metrics.calculate_monthly_summary() == []
