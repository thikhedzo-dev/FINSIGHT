
"""Business service layer for FinSight transactions."""

from datetime import date
from decimal import Decimal
from uuid import UUID

from finsight.models.transaction import (
    PaymentMethod,
    Transaction,
    TransactionType,
)
from finsight.repositories.csv_repository import CsvTransactionRepository


class TransactionService:
    """Coordinate transaction creation and repository operations."""

    def __init__(
            self,
            repository: CsvTransactionRepository,
    ) -> None:
        self.repository = repository

    def create_transaction(
            self,
            *,
            transaction_date: date,
            description: str,
            merchant: str,
            category: str,
            transaction_type: TransactionType,
            amount: Decimal,
            payment_method: PaymentMethod,
    ) -> Transaction:
        """Validate and persist a new financial transaction."""

        if transaction_date > date.today():
            raise ValueError("Transaction date cannot be in the future.")

        transaction = Transaction(
            transaction_date=transaction_date,
            description=description,
            merchant=merchant,
            category=category,
            transaction_type=transaction_type,
            amount=amount,
            currency="ZAR",
            payment_method=payment_method,
        )

        return self.repository.save(transaction)

    def get_transaction(self, transaction_id: UUID | str) -> Transaction:
        """Retrieve one transaction."""
        return self.repository.get_by_id(transaction_id)

    def get_transactions(self) -> list[Transaction]:
        """Retrieve all transactions."""
        return self.repository.get_all()

    def delete_transaction(self, transaction_id: UUID | str) -> None:
        """Delete a transaction."""
        self.repository.delete(transaction_id)

    def get_transaction_count(self) -> int:
        """Return the total number of stored transactions."""
        return len(self.repository.get_all())
