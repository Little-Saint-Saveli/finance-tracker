import sys
import tempfile
import unittest
from datetime import date
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from finance_tracker.analytics import summarize, totals_by_category  # noqa: E402
from finance_tracker.models import (  # noqa: E402
    Category, Expense, Income, Ledger, OperationType, create_operation,
)
from finance_tracker.storage import CsvStorage  # noqa: E402

INC, EXP = OperationType.INCOME, OperationType.EXPENSE


def make_ledger() -> Ledger:
    return Ledger([
        Income(date(2026, 12, 1), Category("Зарплата", INC), "100000"),
        Expense(date(2026, 12, 2), Category("Продукты", EXP), "2500.50", "Магазин, \"Лента\""),
        Expense(date(2026, 12, 3), Category("Продукты", EXP), "1500"),
        Expense(date(2026, 12, 4), Category("Транспорт", EXP), "500"),
    ])


class ModelTests(unittest.TestCase):
    def test_signed_amount(self):
        self.assertEqual(Income(date.today(), Category("Х", INC), 10).signed_amount, 10)
        self.assertEqual(Expense(date.today(), Category("Х", EXP), 10).signed_amount, -10)

    def test_invalid_amounts(self):
        cat = Category("Х", EXP)
        for bad in ("0", "-5", "abc", "NaN", "Infinity", ""):
            with self.assertRaises(ValueError, msg=bad):
                Expense(date.today(), cat, bad)

    def test_category_type_mismatch(self):
        with self.assertRaises(ValueError):
            Expense(date.today(), Category("Зарплата", INC), 1)

    def test_empty_category(self):
        with self.assertRaises(ValueError):
            Category("   ", EXP)

    def test_ledger_totals(self):
        ledger = make_ledger()
        self.assertEqual(ledger.total(INC), Decimal("100000"))
        self.assertEqual(ledger.total(EXP), Decimal("4500.50"))
        self.assertEqual(ledger.balance, Decimal("95499.50"))

    def test_new_category_is_registered(self):
        ledger = Ledger()
        ledger.add(create_operation(EXP, day=date.today(),
                                    category=Category("Кошка", EXP), amount=1))
        self.assertIn("Кошка", [c.name for c in ledger.categories(EXP)])


class AnalyticsTests(unittest.TestCase):
    def test_totals_by_category(self):
        result = totals_by_category(make_ledger(), EXP)
        self.assertEqual([r.category for r in result], ["Продукты", "Транспорт"])
        self.assertEqual(result[0].total, Decimal("4000.50"))
        self.assertAlmostEqual(sum(r.share for r in result), 100.0)

    def test_empty(self):
        self.assertEqual(totals_by_category([], INC), [])

    def test_summary(self):
        s = summarize(make_ledger())
        self.assertEqual((s.income, s.expense), (Decimal("100000"), Decimal("4500.50")))
        self.assertEqual(s.balance, Decimal("95499.50"))


class StorageTests(unittest.TestCase):
    def test_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            storage = CsvStorage(Path(tmp) / "sub" / "ops.csv")
            ledger = make_ledger()
            storage.save(ledger)
            loaded = storage.load()
            self.assertEqual(storage.errors, [])
            self.assertEqual(
                sorted(op.to_row().items() for op in ledger),
                sorted(op.to_row().items() for op in loaded))
            self.assertEqual([type(o) for o in loaded],
                             [Income, Expense, Expense, Expense])

    def test_missing_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(CsvStorage(Path(tmp) / "none.csv").load(), [])

    def test_bad_rows_are_skipped(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "ops.csv"
            path.write_text(
                "id,date,type,category,amount,description\n"
                "1,2026-12-01,income,Зарплата,100,ok\n"
                "2,не-дата,income,Зарплата,100,\n"
                "3,2026-12-01,transfer,Х,100,\n"
                "4,2026-12-01,expense,Еда,-5,\n"
                "5,2026-12-01\n",
                encoding="utf-8")
            storage = CsvStorage(path)
            loaded = storage.load()
            self.assertEqual(len(loaded), 1)
            self.assertEqual(len(storage.errors), 4)


if __name__ == "__main__":
    unittest.main()
