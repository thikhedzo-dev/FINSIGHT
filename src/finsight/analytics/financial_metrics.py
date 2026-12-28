
"""Financial metrics and spending analysis for FinSight."""

from collections import defaultdict
from decimal import Decimal

from finsight.models.transaction import Transaction, TransactionType


ZERO = Decimal("0.00")


class FinancialMetrics:
    """Calculate financial metrics from a collection of transactions."""

    def __init__(self, transactions: list[Transaction]) -> None:
        self.transactions = list(transactions)

    def calculate_totals(self) -> dict[str, Decimal | int]:
        """Calculate income, expenses, net cash flow and transaction count."""

        total_income = sum(
            (
                transaction.amount
                for transaction in self.transactions
                if transaction.transaction_type == TransactionType.INCOME
            ),
            ZERO,
        )

        total_expenses = sum(
            (
                transaction.amount
                for transaction in self.transactions
                if transaction.transaction_type == TransactionType.EXPENSE
            ),
            ZERO,
        )

        net_cash_flow = total_income - total_expenses

        return {
            "total_income": total_income,
            "total_expenses": total_expenses,
            "net_cash_flow": net_cash_flow,
            "current_balance": net_cash_flow,
            "transaction_count": len(self.transactions),
        }

    def calculate_monthly_summary(
            self,
            year: int | None = None,
    ) -> list[dict[str, Decimal | int]]:
        """Calculate monthly income, expenses and net cash flow."""

        monthly_data: dict[tuple[int, int], dict[str, Decimal]] = defaultdict(
            lambda: {
                "income": ZERO,
                "expenses": ZERO,
            }
        )

        for transaction in self.transactions:
            transaction_year = transaction.transaction_date.year
            month = transaction.transaction_date.month

            if year is not None and transaction_year != year:
                continue

            key = (transaction_year, month)

            if transaction.transaction_type == TransactionType.INCOME:
                monthly_data[key]["income"] += transaction.amount
            else:
                monthly_data[key]["expenses"] += transaction.amount

        summary = []

        for (transaction_year, month), values in sorted(monthly_data.items()):
            income = values["income"]
            expenses = values["expenses"]

            summary.append(
                {
                    "year": transaction_year,
                    "month": month,
                    "income": income,
                    "expenses": expenses,
                    "net_cash_flow": income - expenses,
                }
            )

        return summary

    def calculate_category_breakdown(
            self,
    ) -> dict[str, Decimal]:
        """Calculate total expenses grouped by category."""

        category_totals: dict[str, Decimal] = defaultdict(lambda: ZERO)

        for transaction in self.transactions:
            if transaction.transaction_type == TransactionType.EXPENSE:
                category_totals[transaction.category] += transaction.amount

        return dict(sorted(category_totals.items()))

    def calculate_average_transaction(
            self,
    ) -> Decimal:
        """Calculate the average transaction amount."""

        if not self.transactions:
            return ZERO

        total = sum(
            (transaction.amount for transaction in self.transactions),
            ZERO,
        )

        return total / Decimal(len(self.transactions))
