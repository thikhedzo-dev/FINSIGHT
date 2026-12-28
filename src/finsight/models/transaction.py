
from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal
from enum import Enum
from typing import Literal
from uuid import UUID, uuid4

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
)


class TransactionType(str, Enum): # noqa: UP042
    INCOME = "income"
    EXPENSE = "expense"

class PaymentMethod(str, Enum): # noqa: UP042
    CASH = "cash"
    CARD = "card"
    EFT = "eft"
    DEBIT_ORDER = "debit_order"
    OTHER = "other"

class Transaction(BaseModel):
    """
    Immutable financial transaction.

    Represents an income or expense recorded by a FinSight user.
    """

    model_config = ConfigDict(
        frozen=True,
        extra="forbid",
        str_strip_whitespace=True,
        validate_default=True,
    )

    transaction_id: UUID = Field(
        default_factory=uuid4,
        description="Globally unique transaction identifier.",
    )

    transaction_date: date = Field(
        description="Date on which the transaction occurred.",
    )

    description: str = Field(
        min_length=2,
        max_length=200,
    )

    merchant: str = Field(
        min_length=2,
        max_length=100,
    )

    category: str = Field(
        min_length=2,
        max_length=50,
    )

    transaction_type: TransactionType

    amount: Decimal = Field(
        gt=Decimal("0"),
        max_digits=12,
        decimal_places=2,
    )

    currency: Literal["ZAR"] = "ZAR"

    payment_method: PaymentMethod

    created_at: datetime = Field(
        default_factory=lambda: datetime.now(UTC),
    )

    @field_validator("amount", mode="before")
    @classmethod
    def validate_money_input(cls, value: object) -> object:
        """
        Reject binary floating-point values.

        Financial amounts should use Decimal to avoid
        floating-point precision errors.
        """
        if isinstance(value, (float, bool)):
            raise ValueError(
                "Financial amounts must use Decimal, string or integer."
            )

        return value

    @field_validator("amount")
    @classmethod
    def validate_finite_amount(cls, value: Decimal) -> Decimal:
        if not value.is_finite():
            raise ValueError("Transaction amount must be finite.")

        return value

    @field_validator("description", "merchant", "category")
    @classmethod
    def validate_non_empty_text(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("This field cannot be empty.")

        return value

    @field_validator("created_at")
    @classmethod
    def normalize_timestamp(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError(
                "Transaction timestamp must be timezone-aware."
            )

        return value.astimezone(UTC)

    def to_csv_record(self) -> dict[str, str]:
        """Convert the transaction into CSV-compatible values."""

        return {
            "transaction_id": str(self.transaction_id),
            "transaction_date": self.transaction_date.isoformat(),
            "description": self.description,
            "merchant": self.merchant,
            "category": self.category,
            "transaction_type": self.transaction_type.value,
            "amount": format(self.amount, ".2f"),
            "currency": self.currency,
            "payment_method": self.payment_method.value,
            "created_at": self.created_at.isoformat(),
        }

    @classmethod
    def from_csv_record(
            cls,
            record: dict[str, object],
    ) -> Transaction:
        """Reconstruct and validate a transaction from CSV data."""

        return cls.model_validate(record)