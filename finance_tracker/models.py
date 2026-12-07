"""Доменные модели: типы операций, категории, операции и журнал (Ledger)."""

from __future__ import annotations

import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation
from enum import Enum
from typing import Iterable, Iterator, Optional

CENT = Decimal("0.01")


class OperationType(Enum):
    """Тип финансовой операции. Значение — подпись для интерфейса."""

    INCOME = "Доход"
    EXPENSE = "Расход"

    @property
    def code(self) -> str:
        """Машинное имя для хранения в CSV."""
        return self.name.lower()

    @classmethod
    def from_code(cls, code: str) -> "OperationType":
        try:
            return cls[code.strip().upper()]
        except KeyError:
            raise ValueError(f"Неизвестный тип операции: {code!r}") from None

    @classmethod
    def from_label(cls, label: str) -> "OperationType":
        for item in cls:
            if item.value == label:
                return item
        raise ValueError(f"Неизвестный тип операции: {label!r}")


DEFAULT_CATEGORIES = {
    OperationType.INCOME: ["Зарплата", "Подработка", "Подарки", "Прочие доходы"],
    OperationType.EXPENSE: [
        "Продукты", "Транспорт", "Жильё", "Развлечения",
        "Здоровье", "Одежда", "Образование", "Прочие расходы",
    ],
}


@dataclass(frozen=True)
class Category:
    """Категория операций. Неизменяема, поэтому её можно хранить во множествах."""

    name: str
    op_type: OperationType

    def __post_init__(self) -> None:
        name = " ".join(self.name.split())
        if not name:
            raise ValueError("Название категории не может быть пустым")
        object.__setattr__(self, "name", name)

    def __str__(self) -> str:
        return self.name


class FinancialOperation(ABC):
    """Базовый класс финансовой операции (доход или расход)."""

    #: Тип и знак задаются в наследниках.
    op_type: OperationType
    sign: int

    def __init__(
        self,
        day: date,
        category: Category,
        amount: Decimal | str | int | float,
        description: str = "",
        op_id: Optional[str] = None,
    ) -> None:
        if category.op_type is not self.op_type:
            raise ValueError(
                f"Категория «{category.name}» относится к типу "
                f"«{category.op_type.value}», а операция — «{self.op_type.value}»"
            )
        self.id = op_id or uuid.uuid4().hex
        self.date = day
        self.category = category
        self.amount = self._validate_amount(amount)
        self.description = " ".join(str(description).split())

    @staticmethod
    def _validate_amount(value: Decimal | str | int | float) -> Decimal:
        try:
            amount = Decimal(str(value))
            if not amount.is_finite():
                raise ValueError
            amount = amount.quantize(CENT)
        except (InvalidOperation, ValueError):
            raise ValueError("Сумма должна быть числом") from None
        if amount <= 0:
            raise ValueError("Сумма должна быть больше нуля")
        return amount

    @property
    def signed_amount(self) -> Decimal:
        """Сумма со знаком: доходы со знаком «+», расходы — «−»."""
        return self.amount * self.sign

    def to_row(self) -> dict[str, str]:
        return {
            "id": self.id,
            "date": self.date.isoformat(),
            "type": self.op_type.code,
            "category": self.category.name,
            "amount": str(self.amount),
            "description": self.description,
        }

    @staticmethod
    def from_row(row: dict[str, str]) -> "FinancialOperation":
        """Фабрика: создаёт Income или Expense из строки CSV."""
        op_type = OperationType.from_code(row["type"])
        return create_operation(
            op_type,
            day=date.fromisoformat(row["date"].strip()),
            category=Category(row["category"], op_type),
            amount=row["amount"],
            description=row.get("description", ""),
            op_id=(row.get("id") or "").strip() or None,
        )

    def __repr__(self) -> str:
        return (f"{type(self).__name__}({self.date}, {self.category.name!r}, "
                f"{self.amount})")


class Income(FinancialOperation):
    op_type = OperationType.INCOME
    sign = 1


class Expense(FinancialOperation):
    op_type = OperationType.EXPENSE
    sign = -1


_OPERATION_CLASSES = {OperationType.INCOME: Income, OperationType.EXPENSE: Expense}


def create_operation(op_type: OperationType, **kwargs) -> FinancialOperation:
    """Создаёт операцию нужного подкласса по типу."""
    return _OPERATION_CLASSES[op_type](**kwargs)


class Ledger:
    """Журнал: хранит операции и категории, считает итоги."""

    def __init__(self, operations: Iterable[FinancialOperation] = ()) -> None:
        self._operations: dict[str, FinancialOperation] = {}
        self._categories: set[Category] = {
            Category(name, op_type)
            for op_type, names in DEFAULT_CATEGORIES.items()
            for name in names
        }
        for op in operations:
            self.add(op)

    def __iter__(self) -> Iterator[FinancialOperation]:
        return iter(self._operations.values())

    def __len__(self) -> int:
        return len(self._operations)

    @property
    def operations(self) -> list[FinancialOperation]:
        return list(self._operations.values())

    def add(self, op: FinancialOperation) -> None:
        self._operations[op.id] = op
        self._categories.add(op.category)

    def remove(self, op_id: str) -> None:
        self._operations.pop(op_id, None)

    def categories(self, op_type: OperationType) -> list[Category]:
        return sorted((c for c in self._categories if c.op_type is op_type),
                      key=lambda c: c.name.lower())

    def total(self, op_type: OperationType) -> Decimal:
        return sum((op.amount for op in self if op.op_type is op_type), Decimal(0))

    @property
    def balance(self) -> Decimal:
        return self.total(OperationType.INCOME) - self.total(OperationType.EXPENSE)
