
"""Dataset-level data quality profiling for FinSight."""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Iterable
from uuid import UUID

from finsight.models.transaction import Transaction, TransactionType


@dataclass(frozen=True, slots=True)
class DataQualityIssue:
    """A data quality finding associated with a transaction."""

    code: str
    message: str
    severity: str
    transaction_id: UUID | None = None


@dataclass(frozen=True, slots=True)
class DataQualityReport:
    """Summary of a transaction dataset's quality."""

    total_records: int
    completeness_score: float
    consistency_score: float
    overall_score: float
    duplicate_count: int
    future_date_count: int
    unusual_expense_count: int
    issues: tuple[DataQualityIssue, ...]

    @property
    def is_valid(self) -> bool:
        """Return whether the report contains no errors."""
        return not any(issue.severity == "error" for issue in self.issues)

    @property
    def issue_count(self) -> int:
        """Return the total number of reported issues."""
        return len(self.issues)


class DataQualityEngine:
    """Profile transaction datasets and identify quality problems."""

    REQUIRED_FIELDS = (
        "transaction_date",
        "description",
        "merchant",
        "category",
        "transaction_type",
        "amount",
        "currency",
        "payment_method",
    )

    def __init__(
            self,
            *,
            today: date | None = None,
            high_expense_threshold: Decimal | None = None,
    ) -> None:
        if high_expense_threshold is not None:
            if (
                    not high_expense_threshold.is_finite()
                    or high_expense_threshold <= Decimal("0")
            ):
                raise ValueError("Expense threshold must be a positive finite amount.")

        self.today = today or date.today()
        self.high_expense_threshold = high_expense_threshold

    @staticmethod
    def _normalise(value: str) -> str:
        return " ".join(value.casefold().split())

    @classmethod
    def _fingerprint(cls, transaction: Transaction) -> tuple:
        """Build a business fingerprint that excludes generated metadata."""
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

    @classmethod
    def _completeness(cls, transactions: list[Transaction]) -> float:
        """Calculate the percentage of populated required fields."""
        if not transactions:
            return 100.0

        populated = sum(
            value is not None and value != ""
            for transaction in transactions
            for field in cls.REQUIRED_FIELDS
            if (value := getattr(transaction, field)) is not None
        )
        total_fields = len(transactions) * len(cls.REQUIRED_FIELDS)
        return round((populated / total_fields) * 100, 2)

    def profile(
            self,
            transactions: Iterable[Transaction],
    ) -> DataQualityReport:
        """Generate a quality report for a transaction dataset."""
        records = list(transactions)
        issues: list[DataQualityIssue] = []

        seen_ids: set[UUID] = set()
        seen_fingerprints: set[tuple] = set()
        duplicate_count = 0
        future_date_count = 0
        unusual_expense_count = 0

        for transaction in records:
            transaction_id = transaction.transaction_id

            if transaction_id in seen_ids:
                duplicate_count += 1
                issues.append(
                    DataQualityIssue(
                        code="DUPLICATE_TRANSACTION_ID",
                        message="Transaction ID appears more than once.",
                        severity="error",
                        transaction_id=transaction_id,
                    )
                )
            else:
                seen_ids.add(transaction_id)

            fingerprint = self._fingerprint(transaction)
            if fingerprint in seen_fingerprints:
                duplicate_count += 1
                issues.append(
                    DataQualityIssue(
                        code="DUPLICATE_TRANSACTION",
                        message="A matching transaction already exists in the dataset.",
                        severity="error",
                        transaction_id=transaction_id,
                    )
                )
            else:
                seen_fingerprints.add(fingerprint)

            if transaction.transaction_date > self.today:
                future_date_count += 1
                issues.append(
                    DataQualityIssue(
                        code="FUTURE_TRANSACTION_DATE",
                        message="Transaction date is in the future.",
                        severity="error",
                        transaction_id=transaction_id,
                    )
                )

            if (
                    self.high_expense_threshold is not None
                    and transaction.transaction_type == TransactionType.EXPENSE
                    and transaction.amount > self.high_expense_threshold
            ):
                unusual_expense_count += 1
                issues.append(
                    DataQualityIssue(
                        code="HIGH_EXPENSE",
                        message=(
                            "Expense exceeds the configured "
                            "high-expense threshold."
                        ),
                        severity="warning",
                        transaction_id=transaction_id,
                    )
                )

        completeness_score = self._completeness(records)

        affected_records = {
            issue.transaction_id
            for issue in issues
            if issue.severity == "error" and issue.transaction_id is not None
        }

        if not records:
            consistency_score = 100.0
        else:
            consistency_score = round(
                ((len(records) - len(affected_records)) / len(records)) * 100,
                2,
                )

        overall_score = round(
            (completeness_score + consistency_score) / 2,
            2,
            )

        return DataQualityReport(
            total_records=len(records),
            completeness_score=completeness_score,
            consistency_score=consistency_score,
            overall_score=overall_score,
            duplicate_count=duplicate_count,
            future_date_count=future_date_count,
            unusual_expense_count=unusual_expense_count,
            issues=tuple(issues),
        )
