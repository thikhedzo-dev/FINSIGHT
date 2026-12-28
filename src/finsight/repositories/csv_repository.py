
"""CSV-based persistence for FinSight transactions."""

import csv
import os
import tempfile
from pathlib import Path
from threading import RLock
from uuid import UUID

from finsight.models.transaction import Transaction


class RepositoryError(Exception):
    """Base exception for repository operations."""


class DuplicateTransactionError(RepositoryError):
    """Raised when a transaction ID already exists."""


class TransactionNotFoundError(RepositoryError):
    """Raised when a requested transaction does not exist."""


class CsvSchemaError(RepositoryError):
    """Raised when the CSV structure is invalid."""


class CsvTransactionRepository:
    """Persist and retrieve transactions using a CSV file."""

    FIELDNAMES = (
        "transaction_id",
        "transaction_date",
        "description",
        "merchant",
        "category",
        "transaction_type",
        "amount",
        "currency",
        "payment_method",
        "created_at",
    )

    def __init__(self, file_path: str | Path) -> None:
        self.file_path = Path(file_path)
        self._lock = RLock()

        self.file_path.parent.mkdir(parents=True, exist_ok=True)

        if not self.file_path.exists():
            self._write_records([])

    def _read_records(self) -> list[Transaction]:
        """Read and validate all transactions from CSV."""

        if not self.file_path.exists():
            raise RepositoryError("Transaction CSV file does not exist.")

        try:
            with self.file_path.open(
                    mode="r",
                    newline="",
                    encoding="utf-8",
            ) as csv_file:
                reader = csv.DictReader(csv_file)

                if tuple(reader.fieldnames or ()) != self.FIELDNAMES:
                    raise CsvSchemaError(
                        "Transaction CSV contains an invalid schema."
                    )

                transactions = []
                seen_ids = set()

                for row_number, row in enumerate(reader, start=2):
                    if None in row or any(
                            value is None for value in row.values()
                    ):
                        raise CsvSchemaError(
                            f"Malformed CSV row: {row_number}."
                        )

                    try:
                        transaction = Transaction.from_csv_record(row)
                    except Exception as exc:
                        raise RepositoryError(
                            f"Invalid transaction at CSV row {row_number}."
                        ) from exc

                    if transaction.transaction_id in seen_ids:
                        raise CsvSchemaError(
                            f"Duplicate transaction ID at row {row_number}."
                        )

                    seen_ids.add(transaction.transaction_id)
                    transactions.append(transaction)

                return transactions

        except (CsvSchemaError, RepositoryError):
            raise
        except OSError as exc:
            raise RepositoryError(
                "Unable to read transaction CSV file."
            ) from exc

    def _write_records(self, transactions: list[Transaction]) -> None:
        """Atomically replace the CSV file with validated records."""

        temporary_path = None

        try:
            with tempfile.NamedTemporaryFile(
                    mode="w",
                    newline="",
                    encoding="utf-8",
                    dir=self.file_path.parent,
                    prefix=f".{self.file_path.name}.",
                    suffix=".tmp",
                    delete=False,
            ) as temporary_file:
                temporary_path = Path(temporary_file.name)

                writer = csv.DictWriter(
                    temporary_file,
                    fieldnames=self.FIELDNAMES,
                    extrasaction="raise",
                )

                writer.writeheader()

                for transaction in transactions:
                    writer.writerow(transaction.to_csv_record())

                temporary_file.flush()
                os.fsync(temporary_file.fileno())

            os.replace(temporary_path, self.file_path)

        except (OSError, csv.Error, ValueError) as exc:
            raise RepositoryError(
                "Unable to save transaction CSV file."
            ) from exc

        finally:
            if temporary_path is not None and temporary_path.exists():
                temporary_path.unlink(missing_ok=True)

    def save(self, transaction: Transaction) -> Transaction:
        """Save a new transaction."""

        with self._lock:
            transactions = self._read_records()

            if any(
                    item.transaction_id == transaction.transaction_id
                    for item in transactions
            ):
                raise DuplicateTransactionError(
                    f"Transaction {transaction.transaction_id} already exists."
                )

            transactions.append(transaction)
            self._write_records(transactions)

            return transaction

    def get_all(self) -> list[Transaction]:
        """Return all stored transactions."""

        with self._lock:
            return self._read_records()

    def get_by_id(self, transaction_id: UUID | str) -> Transaction:
        """Retrieve a transaction by its UUID."""

        try:
            identifier = UUID(str(transaction_id))
        except (ValueError, TypeError, AttributeError) as exc:
            raise ValueError("Invalid transaction ID.") from exc

        with self._lock:
            for transaction in self._read_records():
                if transaction.transaction_id == identifier:
                    return transaction

        raise TransactionNotFoundError(
            f"Transaction {identifier} was not found."
        )

    def exists(self, transaction_id: UUID | str) -> bool:
        """Check whether a transaction exists."""

        try:
            self.get_by_id(transaction_id)
            return True
        except TransactionNotFoundError:
            return False

    def delete(self, transaction_id: UUID | str) -> None:
        """Delete a transaction by its UUID."""

        transaction = self.get_by_id(transaction_id)

        with self._lock:
            transactions = self._read_records()

            remaining = [
                item
                for item in transactions
                if item.transaction_id != transaction.transaction_id
            ]

            self._write_records(remaining)
