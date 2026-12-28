
from datetime import date
from decimal import Decimal

import pytest
from pydantic import ValidationError

from finsight.models.transaction import (
    PaymentMethod,
    Transaction,
    TransactionType,
)


@pytest.fixture
def valid_transaction():
    return Transaction(
        transaction_date=date(2026, 12, 28),
        description="Weekly grocery shopping",
        merchant="Shoprite",
        category="Groceries",
        transaction_type=TransactionType.EXPENSE,
        amount=Decimal("450.00"),
        payment_method=PaymentMethod.CARD,
    )

def test_transaction_creation(valid_transaction):
    assert valid_transaction.merchant == "Shoprite"
    assert valid_transaction.amount == Decimal("450.00")
    assert valid_transaction.currency == "ZAR"

def test_transaction_has_unique_identifier(valid_transaction):
    another = Transaction(
        transaction_date=date(2026, 12, 28),
        description="Monthly salary",
        merchant="Employer",
        category="Salary",
        transaction_type=TransactionType.INCOME,
        amount=Decimal("15000.00"),
        payment_method=PaymentMethod.EFT,
    )

    assert valid_transaction.transaction_id != another.transaction_id

@pytest.mark.parametrize(
    "amount",
    [
        Decimal("0"),
        Decimal("-10.00"),
        Decimal("-0.01"),
        450.50,
        float("inf"),
        float("nan"),
        True,
    ],
)
def test_invalid_amounts_are_rejected(amount):
    with pytest.raises(ValidationError):
        Transaction(
            transaction_date=date(2026, 12, 28),
            description="Invalid transaction",
            merchant="Shoprite",
            category="Groceries",
            transaction_type=TransactionType.EXPENSE,
            amount=amount,
            payment_method=PaymentMethod.CARD,
        )

def test_csv_serialization_round_trip(valid_transaction):
    record = valid_transaction.to_csv_record()

    restored = Transaction.from_csv_record(record)

    assert restored == valid_transaction

def test_transaction_is_immutable(valid_transaction):
    with pytest.raises(ValidationError):
        valid_transaction.amount = Decimal("900.00")

def test_naive_timestamp_is_rejected():
    with pytest.raises(ValidationError):
        Transaction(
            transaction_date=date(2026, 12, 28),
            description="Invalid timestamp",
            merchant="Shoprite",
            category="Groceries",
            transaction_type=TransactionType.EXPENSE,
            amount=Decimal("100.00"),
            payment_method=PaymentMethod.CARD,
            created_at="2026-12-28T12:00:00",
        )