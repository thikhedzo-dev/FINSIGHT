
"""Advanced transaction validation and duplicate detection."""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date

from finsight.models.transaction import Transaction


@dataclass(frozen=True, slots=True)
class ValidationIssue:
    """A single transaction validation issue."""

    code: str
    message: str


@dataclass(frozen=True, slots=True)
class ValidationResult:
    """Result returned by transaction validation."""

    issues: tuple[ValidationIssue, ...]

    @property
    def is_valid(self) -> bool:
        return not self.issues

    @property
    def errors(self) -> tuple[str, ...]:
        return tuple(issue.message for issue in self.issues)

    @property
    def error_codes(self) -> tuple[str, ...]:
        return tuple(issue.code for issue in self.issues)


class TransactionValidator:
    """Validate transaction business rules and detect exact duplicates."""

    def __init__(self, today: date | None = None) -> None:
        self.today = today or date.today()

    @staticmethod
    def _normalise(value: str) -> str:
        """Normalise text for consistent duplicate comparisons."""
        return " ".join(value.casefold().split())

    @classmethod
    def _fingerprint(cls, transaction: Transaction) -> tuple:
        """
        Create a fingerprint from business fields.

        The transaction UUID and creation timestamp are excluded because
        duplicate imports naturally generate different identifiers and
        creation timestamps.
        """
        return (
            transaction.transaction_date,
            cls._normalise(transaction.description),
            cls._normalise(transaction.merchant),
            cls._normalise(transaction.category),
            transaction.transaction_type.value,
            transaction.amount,
            transaction.currency,
            transaction.payment_method.value,
        )

    def find_duplicate(
            self,
            transaction: Transaction,
            existing_transactions: Iterable[Transaction],
    ) -> Transaction | None:
        """Return the first exact business-field duplicate, if found."""

        target_fingerprint = self._fingerprint(transaction)

        for existing in existing_transactions:
            if existing.transaction_id == transaction.transaction_id:
                continue

            if self._fingerprint(existing) == target_fingerprint:
                return existing

        return None

    def validate(
            self,
            transaction: Transaction,
            existing_transactions: Iterable[Transaction] = (),
    ) -> ValidationResult:
        """Validate a transaction against business rules and existing data."""

        issues: list[ValidationIssue] = []

        if transaction.transaction_date > self.today:
            issues.append(
                ValidationIssue(
                    code="FUTURE_TRANSACTION_DATE",
                    message="Transaction date cannot be in the future.",
                )
            )

        duplicate = self.find_duplicate(
            transaction,
            existing_transactions,
        )

        if duplicate is not None:
            issues.append(
                ValidationIssue(
                    code="DUPLICATE_TRANSACTION",
                    message=(
                        "A transaction with the same date, description, "
                        "merchant, category, type, amount and payment method "
                        f"already exists (ID: {duplicate.transaction_id})."
                    ),
                )
            )

        return ValidationResult(issues=tuple(issues))
