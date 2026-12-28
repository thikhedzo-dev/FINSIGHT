
"""Integration tests for the CSV transaction repository."""

import csv
from datetime import date
from decimal import Decimal

import pytest

from finsight.models.transaction import (
    PaymentMethod,
    Transaction,
    TransactionType,
)
from finsight.repositories.csv_repository import (
    CsvSchemaError,
    CsvTransactionRepository,
    DuplicateTransactionError,
    TransactionNotFoundError,
)


@pytest.fixture
def repository(tmp_path):
    """Create an isolated CSV repository for each test."""
    return CsvTransactionRepository(tmp_path / "transactions.csv")


@pytest.fixture
def sample_transaction():
    """Create a valid transaction for testing."""
    return Transaction(
        transaction_date=date(2026, 12, 28),
        description="Weekly groceries",
        merchant="Shoprite",
        category="Groceries",
        transaction_type=TransactionType.EXPENSE,
        amount=Decimal("450.00"),
        currency="ZAR",
        payment_method=PaymentMethod.CARD,
    )


def test_repository_creates_csv_file(tmp_path):
    file_path = tmp_path / "transactions.csv"

    CsvTransactionRepository(file_path)

    assert file_path.exists()

    with file_path.open(encoding="utf-8", newline="") as csv_file:
        reader = csv.reader(csv_file)
        assert next(reader) == list(CsvTransactionRepository.FIELDNAMES)


def test_save_and_retrieve_transaction(repository, sample_transaction):
    repository.save(sample_transaction)

    retrieved = repository.get_by_id(sample_transaction.transaction_id)

    assert retrieved == sample_transaction


def test_get_all_returns_saved_transactions(repository, sample_transaction):
    repository.save(sample_transaction)

    transactions = repository.get_all()

    assert len(transactions) == 1
    assert transactions[0] == sample_transaction


def test_duplicate_transaction_id_is_rejected(
        repository,
        sample_transaction,
):
    repository.save(sample_transaction)

    with pytest.raises(DuplicateTransactionError):
        repository.save(sample_transaction)


def test_exists_returns_correct_result(repository, sample_transaction):
    assert not repository.exists(sample_transaction.transaction_id)

    repository.save(sample_transaction)

    assert repository.exists(sample_transaction.transaction_id)


def test_delete_removes_transaction(repository, sample_transaction):
    repository.save(sample_transaction)

    repository.delete(sample_transaction.transaction_id)

    assert repository.get_all() == []
    assert not repository.exists(sample_transaction.transaction_id)


def test_missing_transaction_raises_error(repository):
    with pytest.raises(TransactionNotFoundError):
        repository.get_by_id(
            "00000000-0000-0000-0000-000000000001"
        )


def test_invalid_transaction_id_is_rejected(repository):
    with pytest.raises(ValueError, match="Invalid transaction ID"):
        repository.get_by_id("not-a-valid-uuid")


def test_data_persists_after_repository_recreation(
        tmp_path,
        sample_transaction,
):
    file_path = tmp_path / "transactions.csv"

    first_repository = CsvTransactionRepository(file_path)
    first_repository.save(sample_transaction)

    second_repository = CsvTransactionRepository(file_path)

    retrieved = second_repository.get_by_id(
        sample_transaction.transaction_id
    )

    assert retrieved == sample_transaction


def test_invalid_csv_schema_is_rejected(tmp_path):
    file_path = tmp_path / "transactions.csv"
    file_path.write_text("wrong_column,another_column\n1,2\n", encoding="utf-8")

    repository = CsvTransactionRepository.__new__(CsvTransactionRepository)
    repository.file_path = file_path

    from threading import RLock
    repository._lock = RLock()

    with pytest.raises(CsvSchemaError):
        repository.get_all()
