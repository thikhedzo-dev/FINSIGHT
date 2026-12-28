
from datetime import date
from decimal import Decimal

import pytest

from finsight.analytics.anomaly_detection import SpendingAnomalyDetector
from finsight.models.transaction import (
    PaymentMethod,
    Transaction,
    TransactionType,
)


def make_transaction(
        *,
        amount: str,
        merchant: str = "Shoprite",
        category: str = "Groceries",
        transaction_type: TransactionType = TransactionType.EXPENSE,
        day: int = 1,
) -> Transaction:
    return Transaction(
        transaction_date=date(2026, 12, day),
        description=f"Purchase on day {day}",
        merchant=merchant,
        category=category,
        transaction_type=transaction_type,
        amount=Decimal(amount),
        payment_method=PaymentMethod.CARD,
    )


@pytest.fixture
def historical_transactions():
    return [
        make_transaction(amount="100.00", day=1),
        make_transaction(amount="110.00", day=2),
        make_transaction(amount="90.00", day=3),
        make_transaction(amount="105.00", day=4),
        make_transaction(amount="95.00", day=5),
    ]


def test_detects_unusually_large_expense(historical_transactions):
    unusual = make_transaction(amount="500.00", day=6)

    report = SpendingAnomalyDetector().detect(
        [*historical_transactions, unusual]
    )

    assert report.anomaly_count == 2
    assert report.affected_transaction_count == 1
    assert report.high_severity_count == 2
    assert {finding.scope for finding in report.findings} == {
        "merchant",
        "category",
    }


def test_normal_expense_is_not_flagged(historical_transactions):
    normal = make_transaction(amount="105.00", day=6)

    report = SpendingAnomalyDetector().detect(
        [*historical_transactions, normal]
    )

    assert report.anomaly_count == 0


def test_income_is_excluded_from_spending_analysis():
    income = make_transaction(
        amount="50000.00",
        transaction_type=TransactionType.INCOME,
    )

    report = SpendingAnomalyDetector().detect([income])

    assert report.expense_transactions == 0
    assert report.evaluated_comparisons == 0
    assert report.anomaly_count == 0


def test_insufficient_history_is_not_flagged():
    transactions = [
        make_transaction(amount="100.00", day=1),
        make_transaction(amount="1000.00", day=2),
    ]

    report = SpendingAnomalyDetector().detect(transactions)

    assert report.anomaly_count == 0
    assert report.insufficient_history_count == 4


def test_zero_variance_history_is_handled_safely():
    transactions = [
        make_transaction(amount="100.00", day=1),
        make_transaction(amount="100.00", day=2),
        make_transaction(amount="100.00", day=3),
        make_transaction(amount="100.00", day=4),
        make_transaction(amount="100.00", day=5),
        make_transaction(amount="1000.00", day=6),
    ]

    report = SpendingAnomalyDetector().detect(transactions)

    assert report.anomaly_count == 0
    assert report.zero_variance_count == 12
    assert report.detection_coverage == 0.0


def test_high_severity_threshold_is_applied(historical_transactions):
    unusual = make_transaction(amount="500.00", day=6)

    report = SpendingAnomalyDetector(
        high_severity_threshold=5.0,
    ).detect([*historical_transactions, unusual])

    assert all(finding.severity == "high" for finding in report.findings)


def test_merchant_and_category_are_analysed_independently():
    transactions = [
        make_transaction(amount="100.00", day=1),
        make_transaction(amount="110.00", day=2),
        make_transaction(amount="90.00", day=3),
        make_transaction(amount="105.00", day=4),
        make_transaction(amount="95.00", day=5),
        make_transaction(
            amount="500.00",
            merchant="Different Store",
            category="Electronics",
            day=6,
        ),
    ]

    report = SpendingAnomalyDetector().detect(transactions)

    assert report.anomaly_count == 0
    assert report.insufficient_history_count == 12


def test_configurable_minimum_history(historical_transactions):
    unusual = make_transaction(amount="500.00", day=6)

    report = SpendingAnomalyDetector(
        minimum_history=6,
    ).detect([*historical_transactions, unusual])

    assert report.anomaly_count == 0


def test_invalid_detector_configuration_is_rejected():
    with pytest.raises(ValueError):
        SpendingAnomalyDetector(minimum_history=1)

    with pytest.raises(ValueError):
        SpendingAnomalyDetector(z_score_threshold=0)

    with pytest.raises(ValueError):
        SpendingAnomalyDetector(
            z_score_threshold=4.0,
            high_severity_threshold=3.0,
        )


def test_chronological_detection_uses_only_earlier_transactions():
    historical = [
        make_transaction(amount="100.00", day=1),
        make_transaction(amount="110.00", day=2),
        make_transaction(amount="90.00", day=3),
        make_transaction(amount="105.00", day=4),
        make_transaction(amount="95.00", day=5),
    ]

    unusual = make_transaction(amount="500.00", day=6)
    future = make_transaction(amount="10000.00", day=7)

    report = SpendingAnomalyDetector().detect_chronological(
        [*historical, unusual, future]
    )

    unusual_findings = [
        finding
        for finding in report.findings
        if finding.transaction_id == unusual.transaction_id
    ]

    assert len(unusual_findings) == 2
    assert all(finding.baseline_count == 5 for finding in unusual_findings)


def test_chronological_detection_does_not_use_same_day_transactions():
    historical = [
        make_transaction(amount="100.00", day=1),
        make_transaction(amount="110.00", day=2),
        make_transaction(amount="90.00", day=3),
        make_transaction(amount="105.00", day=4),
        make_transaction(amount="95.00", day=5),
    ]

    first_unusual = make_transaction(amount="500.00", day=6)
    second_unusual = make_transaction(amount="10000.00", day=6)

    report = SpendingAnomalyDetector().detect_chronological(
        [*historical, first_unusual, second_unusual]
    )

    same_day_findings = [
        finding
        for finding in report.findings
        if finding.transaction_id in {
            first_unusual.transaction_id,
            second_unusual.transaction_id,
        }
    ]

    assert len(same_day_findings) == 4
    assert all(finding.baseline_count == 5 for finding in same_day_findings)


def test_chronological_detection_is_independent_of_input_order():
    transactions = [
        make_transaction(amount="100.00", day=1),
        make_transaction(amount="110.00", day=2),
        make_transaction(amount="90.00", day=3),
        make_transaction(amount="105.00", day=4),
        make_transaction(amount="95.00", day=5),
        make_transaction(amount="500.00", day=6),
    ]

    detector = SpendingAnomalyDetector()

    ordered_report = detector.detect_chronological(transactions)
    reversed_report = detector.detect_chronological(
        list(reversed(transactions))
    )

    assert ordered_report.anomaly_count == reversed_report.anomaly_count

    assert {
               finding.transaction_id for finding in ordered_report.findings
           } == {
               finding.transaction_id for finding in reversed_report.findings
           }


def test_chronological_detection_excludes_income_from_history():
    transactions = [
        make_transaction(
            amount="50000.00",
            transaction_type=TransactionType.INCOME,
            day=1,
        ),
        make_transaction(amount="100.00", day=2),
        make_transaction(amount="110.00", day=3),
        make_transaction(amount="90.00", day=4),
        make_transaction(amount="105.00", day=5),
        make_transaction(amount="95.00", day=6),
        make_transaction(amount="500.00", day=7),
    ]

    report = SpendingAnomalyDetector().detect_chronological(transactions)

    assert report.expense_transactions == 6
    assert report.anomaly_count == 2
    assert all(
        finding.baseline_count == 5 for finding in report.findings
    )


def test_empty_dataset_returns_empty_report():
    report = SpendingAnomalyDetector().detect([])

    assert report.total_transactions == 0
    assert report.expense_transactions == 0
    assert report.anomaly_count == 0
    assert report.detection_coverage == 100.0


def test_chronological_empty_dataset_returns_empty_report():
    report = SpendingAnomalyDetector().detect_chronological([])

    assert report.total_transactions == 0
    assert report.expense_transactions == 0
    assert report.anomaly_count == 0


def test_finding_contains_historical_statistics(historical_transactions):
    unusual = make_transaction(amount="500.00", day=6)

    report = SpendingAnomalyDetector().detect(
        [*historical_transactions, unusual]
    )

    finding = report.findings[0]

    assert finding.observed_amount == Decimal("500.00")
    assert finding.historical_median == Decimal("100.00")
    assert finding.median_absolute_deviation == Decimal("5.00")
    assert finding.baseline_count == 5
    assert finding.robust_z_score > 3.5


def test_detection_coverage_reflects_insufficient_history():
    transactions = [
        make_transaction(amount="100.00", day=1),
        make_transaction(amount="110.00", day=2),
    ]

    report = SpendingAnomalyDetector().detect(transactions)

    assert report.evaluated_comparisons == 0
    assert report.insufficient_history_count == 4
    assert report.detection_coverage == 0.0


def test_detector_rejects_boolean_configuration():
    with pytest.raises(ValueError):
        SpendingAnomalyDetector(minimum_history=True)

    with pytest.raises(ValueError):
        SpendingAnomalyDetector(z_score_threshold=True)
