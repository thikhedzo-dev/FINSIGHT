
"""Unit tests for the transaction service."""

from datetime import date, timedelta
from decimal import Decimal

import pytest

from finsight.models.transaction import PaymentMethod, TransactionType
from finsight.repositories.csv_repository import CsvTransactionRepository
from finsight.services.transaction_service import (
    TransactionService,
    TransactionValidationError,
)


@pytest.fixture
def service(tmp_path):
    repository = CsvTransactionRepository(
        tmp_path / "transactions.csv"
    )
    return TransactionService(repository)


def test_create_transaction(service):
    transaction = service.create_transaction(
        transaction_date=date.today(),
        description="Monthly groceries",
        merchant="Shoprite",
        category="Groceries",
        transaction_type=TransactionType.EXPENSE,
        amount=Decimal("450.00"),
        payment_method=PaymentMethod.CARD,
    )

    assert transaction.amount == Decimal("450.00")
    assert transaction.merchant == "Shoprite"


def test_created_transaction_is_persisted(service):
    transaction = service.create_transaction(
        transaction_date=date.today(),
        description="Monthly salary",
        merchant="Employer",
        category="Salary",
        transaction_type=TransactionType.INCOME,
        amount=Decimal("15000.00"),
        payment_method=PaymentMethod.EFT,
    )

    retrieved = service.get_transaction(transaction.transaction_id)

    assert retrieved == transaction


def test_get_transactions_returns_all_records(service):
    for index in range(3):
        service.create_transaction(
            transaction_date=date.today(),
            description=f"Purchase {index}",
            merchant="Shoprite",
            category="Groceries",
            transaction_type=TransactionType.EXPENSE,
            amount=Decimal("100.00"),
            payment_method=PaymentMethod.CARD,
        )

    assert len(service.get_transactions()) == 3


def test_transaction_count(service):
    assert service.get_transaction_count() == 0

    service.create_transaction(
        transaction_date=date.today(),
        description="Salary payment",
        merchant="Employer",
        category="Salary",
        transaction_type=TransactionType.INCOME,
        amount=Decimal("15000.00"),
        payment_method=PaymentMethod.EFT,
    )

    assert service.get_transaction_count() == 1


def test_future_transaction_date_is_rejected(service):
    future_date = date.today() + timedelta(days=1)

    with pytest.raises(ValueError, match="future"):
        service.create_transaction(
            transaction_date=future_date,
            description="Future purchase",
            merchant="Shoprite",
            category="Groceries",
            transaction_type=TransactionType.EXPENSE,
            amount=Decimal("100.00"),
            payment_method=PaymentMethod.CARD,
        )


def test_delete_transaction(service):
    transaction = service.create_transaction(
        transaction_date=date.today(),
        description="Electricity",
        merchant="Eskom",
        category="Utilities",
        transaction_type=TransactionType.EXPENSE,
        amount=Decimal("800.00"),
        payment_method=PaymentMethod.EFT,
    )

    service.delete_transaction(transaction.transaction_id)

    assert service.get_transactions() == []

def test_duplicate_transaction_is_rejected(service):
    transaction_data = {
        "transaction_date": date.today(),
        "description": "Weekly groceries",
        "merchant": "Shoprite",
        "category": "Groceries",
        "transaction_type": TransactionType.EXPENSE,
        "amount": Decimal("450.00"),
        "payment_method": PaymentMethod.CARD,
    }

    service.create_transaction(**transaction_data)

    with pytest.raises(TransactionValidationError) as exc_info:
        service.create_transaction(**transaction_data)

    assert "DUPLICATE_TRANSACTION" in exc_info.value.result.error_codes
    assert service.get_transaction_count() == 1

def test_future_transaction_is_rejected_by_validator(service):
    future_date = date.today() + timedelta(days=1)

    with pytest.raises(TransactionValidationError) as exc_info:
        service.create_transaction(
            transaction_date=future_date,
            description="Future purchase",
            merchant="Shoprite",
            category="Groceries",
            transaction_type=TransactionType.EXPENSE,
            amount=Decimal("100.00"),
            payment_method=PaymentMethod.CARD,
        )

    assert "FUTURE_TRANSACTION_DATE" in exc_info.value.result.error_codes
    assert service.get_transaction_count() == 0

def test_valid_different_transactions_are_both_saved(service):
    service.create_transaction(
        transaction_date=date.today(),
        description="Groceries",
        merchant="Shoprite",
        category="Groceries",
        transaction_type=TransactionType.EXPENSE,
        amount=Decimal("450.00"),
        payment_method=PaymentMethod.CARD,
    )

    service.create_transaction(
        transaction_date=date.today(),
        description="Transport",
        merchant="Bolt",
        category="Transport",
        transaction_type=TransactionType.EXPENSE,
        amount=Decimal("450.00"),
        payment_method=PaymentMethod.CARD,
    )

    assert service.get_transaction_count() == 2