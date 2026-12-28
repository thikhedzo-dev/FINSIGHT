
"""Unit tests for transaction validation and duplicate detection."""

from datetime import date, timedelta
from decimal import Decimal

import pytest

from finsight.models.transaction import (
    PaymentMethod,
    Transaction,
    TransactionType,
)
from finsight.validation.transaction_validator import TransactionValidator


@pytest.fixture
def sample_transaction():
    return Transaction(
        transaction_date=date.today(),
        description="Weekly groceries",
        merchant="Shoprite",
        category="Groceries",
        transaction_type=TransactionType.EXPENSE,
        amount=Decimal("450.00"),
        currency="ZAR",
        payment_method=PaymentMethod.CARD,
    )


@pytest.fixture
def validator():
    return TransactionValidator(today=date.today())


def test_valid_transaction_passes_validation(
        validator,
        sample_transaction,
):
    result = validator.validate(sample_transaction)

    assert result.is_valid
    assert result.issues == ()


def test_future_transaction_date_is_rejected(sample_transaction):
    future_transaction = sample_transaction.model_copy(
        update={
            "transaction_date": date.today() + timedelta(days=1)
        }
    )

    result = TransactionValidator().validate(future_transaction)

    assert not result.is_valid
    assert "FUTURE_TRANSACTION_DATE" in result.error_codes


def test_exact_duplicate_is_detected(
        validator,
        sample_transaction,
):
    duplicate = sample_transaction.model_copy(
        update={
            "transaction_id": __import__("uuid").uuid4()
        }
    )

    result = validator.validate(
        duplicate,
        existing_transactions=[sample_transaction],
    )

    assert not result.is_valid
    assert "DUPLICATE_TRANSACTION" in result.error_codes


def test_duplicate_detection_ignores_text_case(
        validator,
        sample_transaction,
):
    similar_transaction = sample_transaction.model_copy(
        update={
            "transaction_id": __import__("uuid").uuid4(),
            "description": "WEEKLY GROCERIES",
            "merchant": "SHOPRITE",
            "category": "GROCERIES",
        }
    )

    result = validator.validate(
        similar_transaction,
        existing_transactions=[sample_transaction],
    )

    assert "DUPLICATE_TRANSACTION" in result.error_codes


def test_different_amount_is_not_a_duplicate(
        validator,
        sample_transaction,
):
    different_transaction = sample_transaction.model_copy(
        update={
            "transaction_id": __import__("uuid").uuid4(),
            "amount": Decimal("500.00"),
        }
    )

    result = validator.validate(
        different_transaction,
        existing_transactions=[sample_transaction],
    )

    assert result.is_valid


def test_same_transaction_id_is_not_treated_as_duplicate(
        validator,
        sample_transaction,
):
    result = validator.validate(
        sample_transaction,
        existing_transactions=[sample_transaction],
    )

    assert result.is_valid


def test_find_duplicate_returns_matching_transaction(
        validator,
        sample_transaction,
):
    duplicate = sample_transaction.model_copy(
        update={
            "transaction_id": __import__("uuid").uuid4()
        }
    )

    found = validator.find_duplicate(
        duplicate,
        [sample_transaction],
    )

    assert found == sample_transaction


def test_validation_result_exposes_error_messages(
        validator,
        sample_transaction,
):
    future_transaction = sample_transaction.model_copy(
        update={
            "transaction_date": date.today() + timedelta(days=2)
        }
    )

    result = validator.validate(future_transaction)

    assert len(result.errors) == 1
    assert "future" in result.errors[0].lower()


def test_whitespace_differences_are_normalised(
        validator,
        sample_transaction,
):
    similar_transaction = sample_transaction.model_copy(
        update={
            "transaction_id": __import__("uuid").uuid4(),
            "description": "  Weekly   groceries  ",
            "merchant": " Shoprite ",
        }
    )

    result = validator.validate(
        similar_transaction,
        existing_transactions=[sample_transaction],
    )

    assert "DUPLICATE_TRANSACTION" in result.error_codes
