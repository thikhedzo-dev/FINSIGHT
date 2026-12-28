
from datetime import date, timedelta
from decimal import Decimal

import pytest

from finsight.models.transaction import PaymentMethod, Transaction, TransactionType
from finsight.validation.data_quality import DataQualityEngine


def make_transaction(
        *,
        description: str = "Grocery shopping",
        amount: str = "250.00",
        transaction_date: date = date(2026, 12, 20),
        transaction_type: TransactionType = TransactionType.EXPENSE,
) -> Transaction:
    return Transaction(
        transaction_date=transaction_date,
        description=description,
        merchant="Shoprite",
        category="Groceries",
        transaction_type=transaction_type,
        amount=Decimal(amount),
        payment_method=PaymentMethod.CARD,
    )


def test_empty_dataset_has_perfect_scores():
    report = DataQualityEngine(today=date(2026, 12, 28)).profile([])

    assert report.total_records == 0
    assert report.completeness_score == 100.0
    assert report.consistency_score == 100.0
    assert report.overall_score == 100.0
    assert report.is_valid


def test_valid_dataset_has_perfect_scores():
    transactions = [
        make_transaction(),
        make_transaction(description="Transport", amount="80.00"),
    ]

    report = DataQualityEngine(today=date(2026, 12, 28)).profile(transactions)

    assert report.total_records == 2
    assert report.completeness_score == 100.0
    assert report.consistency_score == 100.0
    assert report.overall_score == 100.0
    assert report.issue_count == 0


def test_duplicate_transactions_are_detected():
    transaction = make_transaction()
    report = DataQualityEngine(today=date(2026, 12, 28)).profile(
        [transaction, transaction]
    )

    assert report.duplicate_count == 2
    assert report.consistency_score == 50.0
    assert "DUPLICATE_TRANSACTION_ID" in {
        issue.code for issue in report.issues
    }
    assert "DUPLICATE_TRANSACTION" in {
        issue.code for issue in report.issues
    }


def test_future_transaction_date_is_detected():
    future_transaction = make_transaction(
        transaction_date=date(2026, 12, 29)
    )

    report = DataQualityEngine(today=date(2026, 12, 28)).profile(
        [future_transaction]
    )

    assert report.future_date_count == 1
    assert not report.is_valid
    assert report.issues[0].code == "FUTURE_TRANSACTION_DATE"


def test_high_expense_threshold_generates_warning():
    transaction = make_transaction(amount="5000.00")

    report = DataQualityEngine(
        today=date(2026, 12, 28),
        high_expense_threshold=Decimal("3000.00"),
    ).profile([transaction])

    assert report.unusual_expense_count == 1
    assert report.is_valid
    assert report.issues[0].severity == "warning"
    assert report.issues[0].code == "HIGH_EXPENSE"


def test_income_is_not_flagged_as_high_expense():
    transaction = make_transaction(
        amount="25000.00",
        transaction_type=TransactionType.INCOME,
    )

    report = DataQualityEngine(
        today=date(2026, 12, 28),
        high_expense_threshold=Decimal("3000.00"),
    ).profile([transaction])

    assert report.unusual_expense_count == 0


def test_invalid_threshold_is_rejected():
    with pytest.raises(ValueError):
        DataQualityEngine(high_expense_threshold=Decimal("-10.00"))


def test_duplicate_with_different_description_is_not_detected():
    transactions = [
        make_transaction(description="Grocery shopping"),
        make_transaction(description="Monthly groceries"),
    ]

    report = DataQualityEngine(today=date(2026, 12, 28)).profile(transactions)

    assert report.duplicate_count == 0
    assert report.is_valid
