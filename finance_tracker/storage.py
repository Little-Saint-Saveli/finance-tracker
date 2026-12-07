"""Сохранение и загрузка операций в CSV-файл."""

from __future__ import annotations

import csv
import os
import tempfile
from pathlib import Path
from typing import Iterable

from .models import FinancialOperation

FIELDS = ["id", "date", "type", "category", "amount", "description"]


class CsvStorage:
    """Хранилище операций в CSV (UTF-8 с BOM — файл корректно открывается в Excel)."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        #: Сообщения о строках, которые не удалось прочитать при последней загрузке.
        self.errors: list[str] = []

    def load(self) -> list[FinancialOperation]:
        self.errors = []
        if not self.path.exists():
            return []
        operations: list[FinancialOperation] = []
        with self.path.open("r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            for line_no, row in enumerate(reader, start=2):
                try:
                    operations.append(FinancialOperation.from_row(row))
                except (ValueError, KeyError, AttributeError, TypeError) as exc:
                    self.errors.append(f"строка {line_no}: {exc}")
        return operations

    def save(self, operations: Iterable[FinancialOperation]) -> None:
        """Атомарная запись: сначала во временный файл, затем замена оригинала."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp_name = tempfile.mkstemp(
            dir=self.path.parent, prefix=self.path.stem + "_", suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8-sig", newline="") as f:
                writer = csv.DictWriter(f, fieldnames=FIELDS)
                writer.writeheader()
                for op in sorted(operations, key=lambda o: o.date):
                    writer.writerow(op.to_row())
            os.replace(tmp_name, self.path)
        except BaseException:
            if os.path.exists(tmp_name):
                os.remove(tmp_name)
            raise
