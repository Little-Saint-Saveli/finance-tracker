"""Простая аналитика: суммы по категориям и общая сводка."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Iterable

from .models import FinancialOperation, OperationType


@dataclass(frozen=True)
class CategoryTotal:
    category: str
    total: Decimal
    share: float  # доля от суммы всех категорий, 0..100


@dataclass(frozen=True)
class Summary:
    income: Decimal
    expense: Decimal

    @property
    def balance(self) -> Decimal:
        return self.income - self.expense


def totals_by_category(
    operations: Iterable[FinancialOperation], op_type: OperationType
) -> list[CategoryTotal]:
    """Суммы по категориям для заданного типа, от большей к меньшей."""
    sums: dict[str, Decimal] = {}
    for op in operations:
        if op.op_type is op_type:
            sums[op.category.name] = sums.get(op.category.name, Decimal(0)) + op.amount
    grand_total = sum(sums.values(), Decimal(0))
    result = [
        CategoryTotal(name, total,
                      float(total / grand_total * 100) if grand_total else 0.0)
        for name, total in sums.items()
    ]
    result.sort(key=lambda item: (-item.total, item.category.lower()))
    return result


def summarize(operations: Iterable[FinancialOperation]) -> Summary:
    income = expense = Decimal(0)
    for op in operations:
        if op.op_type is OperationType.INCOME:
            income += op.amount
        else:
            expense += op.amount
    return Summary(income, expense)
