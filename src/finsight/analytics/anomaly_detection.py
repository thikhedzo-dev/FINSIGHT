
"""Robust spending anomaly detection for FinSight.

Supports retrospective and chronological anomaly detection using
merchant-level and category-level historical spending patterns.
"""

from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from decimal import Decimal
from statistics import median
from uuid import UUID

from finsight.models.transaction import Transaction, TransactionType


@dataclass(frozen=True, slots=True)
class AnomalyFinding:
    """Represents one statistically unusual expense."""

    transaction_id: UUID
    scope: str
    observed_amount: Decimal
    historical_median: Decimal
    median_absolute_deviation: Decimal
    robust_z_score: float
    baseline_count: int
    severity: str


@dataclass(frozen=True, slots=True)
class AnomalyReport:
    """Structured results from an anomaly detection operation."""

    total_transactions: int
    expense_transactions: int
    evaluated_comparisons: int
    insufficient_history_count: int
    zero_variance_count: int
    findings: tuple[AnomalyFinding, ...]

    @property
    def anomaly_count(self) -> int:
        """Number of anomaly findings."""
        return len(self.findings)

    @property
    def affected_transaction_count(self) -> int:
        """Number of distinct transactions flagged."""
        return len({finding.transaction_id for finding in self.findings})

    @property
    def detection_coverage(self) -> float:
        """Percentage of comparisons with a usable statistical baseline."""
        total = (
                self.evaluated_comparisons
                + self.insufficient_history_count
                + self.zero_variance_count
        )

        if total == 0:
            return 100.0

        return round(
            self.evaluated_comparisons / total * 100,
            2,
            )

    @property
    def high_severity_count(self) -> int:
        """Number of high-severity anomaly findings."""
        return sum(
            finding.severity == "high"
            for finding in self.findings
        )

    @property
    def warning_count(self) -> int:
        """Number of warning-level anomaly findings."""
        return sum(
            finding.severity == "warning"
            for finding in self.findings
        )


class SpendingAnomalyDetector:
    """Detect unusually high expenses against historical spending patterns."""

    SCOPES = ("merchant", "category")
    MAD_CONSTANT = Decimal("0.6745")
    ZERO = Decimal("0")

    def __init__(
            self,
            *,
            minimum_history: int = 5,
            z_score_threshold: float = 3.5,
            high_severity_threshold: float = 5.0,
    ) -> None:
        if (
                isinstance(minimum_history, bool)
                or not isinstance(minimum_history, int)
                or minimum_history < 2
        ):
            raise ValueError("Minimum history must be an integer of at least 2.")

        if (
                isinstance(z_score_threshold, bool)
                or not isinstance(z_score_threshold, (int, float))
                or z_score_threshold <= 0
        ):
            raise ValueError("Z-score threshold must be positive.")

        if (
                isinstance(high_severity_threshold, bool)
                or not isinstance(high_severity_threshold, (int, float))
                or high_severity_threshold < z_score_threshold
        ):
            raise ValueError(
                "High severity threshold must be greater than or equal "
                "to the detection threshold."
            )

        self.minimum_history = minimum_history
        self.z_score_threshold = float(z_score_threshold)
        self.high_severity_threshold = float(high_severity_threshold)

    @staticmethod
    def _normalise(value: str) -> str:
        """Normalise text for consistent grouping."""
        return " ".join(value.casefold().split())

    @classmethod
    def _group_key(
            cls,
            transaction: Transaction,
            scope: str,
    ) -> str:
        """Return the grouping key for merchant or category analysis."""
        if scope == "merchant":
            return cls._normalise(transaction.merchant)

        if scope == "category":
            return cls._normalise(transaction.category)

        raise ValueError(f"Unsupported analysis scope: {scope}")

    @classmethod
    def _robust_statistics(
            cls,
            amounts: list[Decimal],
    ) -> tuple[Decimal, Decimal]:
        """Calculate median and median absolute deviation."""
        historical_median = Decimal(str(median(amounts)))

        deviations = [
            abs(amount - historical_median)
            for amount in amounts
        ]

        mad = Decimal(str(median(deviations)))

        return historical_median, mad

    def _evaluate(
            self,
            transaction: Transaction,
            *,
            scope: str,
            historical_amounts: list[Decimal],
    ) -> tuple[AnomalyFinding | None, str]:
        """Evaluate one expense against its historical baseline.

        Returns a finding and a status:
        anomaly, normal, insufficient_history, or zero_variance.
        """
        if len(historical_amounts) < self.minimum_history:
            return None, "insufficient_history"

        historical_median, mad = self._robust_statistics(
            historical_amounts
        )

        if mad == self.ZERO:
            return None, "zero_variance"

        robust_z_score = float(
            self.MAD_CONSTANT
            * (transaction.amount - historical_median)
            / mad
        )

        # Only unusually high expenses are flagged.
        if robust_z_score < self.z_score_threshold:
            return None, "normal"

        severity = (
            "high"
            if robust_z_score >= self.high_severity_threshold
            else "warning"
        )

        finding = AnomalyFinding(
            transaction_id=transaction.transaction_id,
            scope=scope,
            observed_amount=transaction.amount,
            historical_median=historical_median,
            median_absolute_deviation=mad,
            robust_z_score=round(robust_z_score, 4),
            baseline_count=len(historical_amounts),
            severity=severity,
        )

        return finding, "anomaly"

    @staticmethod
    def _create_report(
            records: list[Transaction],
            expense_count: int,
            evaluated: int,
            insufficient: int,
            zero_variance: int,
            findings: list[AnomalyFinding],
    ) -> AnomalyReport:
        """Create a consistently ordered anomaly report."""
        findings.sort(
            key=lambda finding: (
                -finding.robust_z_score,
                finding.scope,
                str(finding.transaction_id),
            )
        )

        return AnomalyReport(
            total_transactions=len(records),
            expense_transactions=expense_count,
            evaluated_comparisons=evaluated,
            insufficient_history_count=insufficient,
            zero_variance_count=zero_variance,
            findings=tuple(findings),
        )

    def detect(
            self,
            transactions: Iterable[Transaction],
    ) -> AnomalyReport:
        """Perform retrospective analysis using the complete dataset."""
        records = list(transactions)

        groups: dict[
            str,
            dict[str, list[tuple[int, Decimal]]],
        ] = {
            scope: defaultdict(list)
            for scope in self.SCOPES
        }

        expense_indices: list[int] = []

        for index, transaction in enumerate(records):
            if transaction.transaction_type != TransactionType.EXPENSE:
                continue

            expense_indices.append(index)

            for scope in self.SCOPES:
                key = self._group_key(transaction, scope)
                groups[scope][key].append(
                    (index, transaction.amount)
                )

        findings: list[AnomalyFinding] = []
        evaluated = 0
        insufficient = 0
        zero_variance = 0

        for index in expense_indices:
            transaction = records[index]

            for scope in self.SCOPES:
                key = self._group_key(transaction, scope)

                historical_amounts = [
                    amount
                    for historical_index, amount in groups[scope][key]
                    if historical_index != index
                ]

                finding, status = self._evaluate(
                    transaction,
                    scope=scope,
                    historical_amounts=historical_amounts,
                )

                if status == "insufficient_history":
                    insufficient += 1
                elif status == "zero_variance":
                    zero_variance += 1
                else:
                    evaluated += 1

                if finding is not None:
                    findings.append(finding)

        return self._create_report(
            records,
            len(expense_indices),
            evaluated,
            insufficient,
            zero_variance,
            findings,
        )

    def detect_chronological(
            self,
            transactions: Iterable[Transaction],
    ) -> AnomalyReport:
        """Detect anomalies using only expenses from earlier dates.

        All transactions on the same date are evaluated before any
        transaction from that date enters the historical baseline.
        """
        records = list(transactions)

        dated_records = sorted(
            records,
            key=lambda transaction: transaction.transaction_date,
        )

        history: dict[str, dict[str, list[Decimal]]] = {
            scope: defaultdict(list)
            for scope in self.SCOPES
        }

        findings: list[AnomalyFinding] = []
        expense_count = 0
        evaluated = 0
        insufficient = 0
        zero_variance = 0

        position = 0

        while position < len(dated_records):
            current_date = dated_records[position].transaction_date
            daily_records: list[Transaction] = []

            while (
                    position < len(dated_records)
                    and dated_records[position].transaction_date == current_date
            ):
                daily_records.append(dated_records[position])
                position += 1

            # Evaluate the complete date against previous dates only.
            for transaction in daily_records:
                if transaction.transaction_type != TransactionType.EXPENSE:
                    continue

                expense_count += 1

                for scope in self.SCOPES:
                    key = self._group_key(transaction, scope)

                    finding, status = self._evaluate(
                        transaction,
                        scope=scope,
                        historical_amounts=history[scope][key],
                    )

                    if status == "insufficient_history":
                        insufficient += 1
                    elif status == "zero_variance":
                        zero_variance += 1
                    else:
                        evaluated += 1

                    if finding is not None:
                        findings.append(finding)

            # Update history only after the date has been evaluated.
            for transaction in daily_records:
                if transaction.transaction_type != TransactionType.EXPENSE:
                    continue

                for scope in self.SCOPES:
                    key = self._group_key(transaction, scope)
                    history[scope][key].append(transaction.amount)

        return self._create_report(
            records,
            expense_count,
            evaluated,
            insufficient,
            zero_variance,
            findings,
        )
