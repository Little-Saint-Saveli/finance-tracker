"""Точка входа: python main.py"""

from pathlib import Path
from tkinter import messagebox

from finance_tracker.gui import MainWindow
from finance_tracker.models import Ledger
from finance_tracker.storage import CsvStorage

DATA_FILE = Path(__file__).resolve().parent / "data" / "operations.csv"


def main() -> None:
    storage = CsvStorage(DATA_FILE)
    ledger = Ledger(storage.load())
    app = MainWindow(ledger, storage)
    if storage.errors:
        shown = "\n".join(storage.errors[:10])
        messagebox.showwarning(
            "Часть данных пропущена",
            f"Не удалось прочитать строк: {len(storage.errors)}\n\n{shown}",
            parent=app)
    app.mainloop()


if __name__ == "__main__":
    main()
