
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
from finsight.validation.transaction_validator import (
    TransactionValidator,
    ValidationResult,
)


class TransactionValidationError(ValueError):
    """Raised when a transaction fails business validation."""

    def __init__(self, result: ValidationResult) -> None:
        self.result = result
        self.errors = result.errors
        super().__init__("; ".join(result.errors))

class TransactionService:
    """Coordinate transaction creation, validation and persistence."""

    def __init__(
            self,
            repository: CsvTransactionRepository,
            validator: TransactionValidator | None = None,
    ) -> None:
        self.repository = repository
        self.validator = validator or TransactionValidator()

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

        existing_transactions = self.repository.get_all()

        result = self.validator.validate(
            transaction,
            existing_transactions=existing_transactions,
        )

        if not result.is_valid:
            raise TransactionValidationError(result)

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