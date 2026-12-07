"""Графический интерфейс на Tkinter."""

from __future__ import annotations

import tkinter as tk
from datetime import date, datetime
from decimal import Decimal
from tkinter import messagebox, ttk

from .analytics import summarize, totals_by_category
from .models import (
    Category, FinancialOperation, Ledger, OperationType, create_operation,
)
from .storage import CsvStorage

DATE_FORMATS = ("%d.%m.%Y", "%Y-%m-%d")
DISPLAY_DATE = "%d.%m.%Y"
ALL_TYPES = "Все"
INCOME_COLOR = "#1b7f3b"
EXPENSE_COLOR = "#b3261e"


def money(value: Decimal) -> str:
    """1234.5 -> '1 234.50'."""
    return f"{value:,.2f}".replace(",", " ")


def parse_date(text: str) -> date:
    text = text.strip()
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    raise ValueError("Дата должна быть в формате ДД.ММ.ГГГГ")


def parse_amount(text: str) -> str:
    cleaned = text.replace(" ", "").replace(" ", "").replace(",", ".")
    if not cleaned:
        raise ValueError("Введите сумму")
    return cleaned


class MainWindow(tk.Tk):
    def __init__(self, ledger: Ledger, storage: CsvStorage) -> None:
        super().__init__()
        self.ledger = ledger
        self.storage = storage

        self.title("Учёт доходов и расходов")
        self.geometry("920x640")
        self.minsize(820, 540)

        self._build_summary()
        self._build_form()
        self._build_tabs()

        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self._refresh_categories()
        self.refresh()

    # ------------------------------------------------------------------ UI
    def _build_summary(self) -> None:
        frame = ttk.Frame(self, padding=(10, 10, 10, 0))
        frame.pack(fill="x")
        self.income_var = tk.StringVar()
        self.expense_var = tk.StringVar()
        self.balance_var = tk.StringVar()
        self.balance_label = None
        for column, (title, var, color) in enumerate((
            ("Доходы", self.income_var, INCOME_COLOR),
            ("Расходы", self.expense_var, EXPENSE_COLOR),
            ("Баланс", self.balance_var, None),
        )):
            box = ttk.LabelFrame(frame, text=title, padding=8)
            box.grid(row=0, column=column, sticky="ew", padx=4)
            frame.columnconfigure(column, weight=1)
            label = tk.Label(box, textvariable=var, font=("TkDefaultFont", 16, "bold"))
            if color:
                label.configure(fg=color)
            else:
                self.balance_label = label
            label.pack()

    def _build_form(self) -> None:
        form = ttk.LabelFrame(self, text="Новая операция", padding=10)
        form.pack(fill="x", padx=14, pady=10)

        self.type_var = tk.StringVar(value=OperationType.EXPENSE.value)
        self.category_var = tk.StringVar()
        self.amount_var = tk.StringVar()
        self.date_var = tk.StringVar(value=date.today().strftime(DISPLAY_DATE))
        self.desc_var = tk.StringVar()

        ttk.Label(form, text="Тип").grid(row=0, column=0, sticky="w")
        ttk.Label(form, text="Категория").grid(row=0, column=1, sticky="w")
        ttk.Label(form, text="Сумма").grid(row=0, column=2, sticky="w")
        ttk.Label(form, text="Дата").grid(row=0, column=3, sticky="w")
        ttk.Label(form, text="Описание").grid(row=0, column=4, sticky="w")

        self.type_box = ttk.Combobox(
            form, textvariable=self.type_var, state="readonly", width=10,
            values=[t.value for t in OperationType])
        self.type_box.grid(row=1, column=0, padx=(0, 8), sticky="w")
        self.type_box.bind("<<ComboboxSelected>>", lambda _e: self._refresh_categories())

        # Категорию можно выбрать из списка или ввести новую.
        self.category_box = ttk.Combobox(form, textvariable=self.category_var, width=20)
        self.category_box.grid(row=1, column=1, padx=(0, 8), sticky="w")

        amount_entry = ttk.Entry(form, textvariable=self.amount_var, width=12)
        amount_entry.grid(row=1, column=2, padx=(0, 8), sticky="w")
        ttk.Entry(form, textvariable=self.date_var, width=12).grid(
            row=1, column=3, padx=(0, 8), sticky="w")
        desc_entry = ttk.Entry(form, textvariable=self.desc_var)
        desc_entry.grid(row=1, column=4, padx=(0, 8), sticky="ew")
        form.columnconfigure(4, weight=1)

        ttk.Button(form, text="Добавить", command=self._add_operation).grid(
            row=1, column=5)
        for widget in (amount_entry, desc_entry):
            widget.bind("<Return>", lambda _e: self._add_operation())

    def _build_tabs(self) -> None:
        notebook = ttk.Notebook(self)
        notebook.pack(fill="both", expand=True, padx=14, pady=(0, 14))
        ops_tab = ttk.Frame(notebook, padding=8)
        stats_tab = ttk.Frame(notebook, padding=8)
        notebook.add(ops_tab, text="Операции")
        notebook.add(stats_tab, text="Аналитика")
        self._build_operations_tab(ops_tab)
        self._build_analytics_tab(stats_tab)

    def _build_operations_tab(self, parent: ttk.Frame) -> None:
        bar = ttk.Frame(parent)
        bar.pack(fill="x", pady=(0, 6))
        ttk.Label(bar, text="Показывать:").pack(side="left")
        self.filter_var = tk.StringVar(value=ALL_TYPES)
        filter_box = ttk.Combobox(
            bar, textvariable=self.filter_var, state="readonly", width=10,
            values=[ALL_TYPES] + [t.value for t in OperationType])
        filter_box.pack(side="left", padx=6)
        filter_box.bind("<<ComboboxSelected>>", lambda _e: self.refresh())
        ttk.Button(bar, text="Удалить выбранные",
                   command=self._delete_selected).pack(side="right")

        columns = ("date", "type", "category", "amount", "description")
        table_frame = ttk.Frame(parent)
        table_frame.pack(fill="both", expand=True)
        self.tree = ttk.Treeview(table_frame, columns=columns, show="headings",
                                 selectmode="extended")
        for col, title, width, anchor in (
            ("date", "Дата", 100, "center"),
            ("type", "Тип", 80, "center"),
            ("category", "Категория", 150, "w"),
            ("amount", "Сумма", 120, "e"),
            ("description", "Описание", 300, "w"),
        ):
            self.tree.heading(col, text=title)
            self.tree.column(col, width=width, anchor=anchor,
                             stretch=(col == "description"))
        self.tree.tag_configure("income", foreground=INCOME_COLOR)
        self.tree.tag_configure("expense", foreground=EXPENSE_COLOR)
        scroll = ttk.Scrollbar(table_frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        self.tree.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        self.tree.bind("<Delete>", lambda _e: self._delete_selected())

    def _build_analytics_tab(self, parent: ttk.Frame) -> None:
        bar = ttk.Frame(parent)
        bar.pack(fill="x", pady=(0, 6))
        ttk.Label(bar, text="Суммы по категориям:").pack(side="left")
        self.stats_type_var = tk.StringVar(value=OperationType.EXPENSE.value)
        stats_box = ttk.Combobox(
            bar, textvariable=self.stats_type_var, state="readonly", width=10,
            values=[t.value for t in OperationType])
        stats_box.pack(side="left", padx=6)
        stats_box.bind("<<ComboboxSelected>>", lambda _e: self._refresh_analytics())

        self.stats_tree = ttk.Treeview(
            parent, columns=("category", "total", "share"), show="headings", height=8)
        for col, title, width, anchor in (
            ("category", "Категория", 220, "w"),
            ("total", "Сумма", 140, "e"),
            ("share", "Доля", 80, "e"),
        ):
            self.stats_tree.heading(col, text=title)
            self.stats_tree.column(col, width=width, anchor=anchor)
        self.stats_tree.pack(fill="x")

        # Простая столбчатая диаграмма на Canvas.
        self.canvas = tk.Canvas(parent, height=220, bg="white",
                                highlightthickness=1, highlightbackground="#cccccc")
        self.canvas.pack(fill="both", expand=True, pady=(8, 0))
        self.canvas.bind("<Configure>", lambda _e: self._draw_chart())
        self._chart_data: list = []

    # ------------------------------------------------------------ Actions
    def _selected_form_type(self) -> OperationType:
        return OperationType.from_label(self.type_var.get())

    def _refresh_categories(self) -> None:
        names = [c.name for c in self.ledger.categories(self._selected_form_type())]
        self.category_box.configure(values=names)
        self.category_var.set(names[0] if names else "")

    def _add_operation(self) -> None:
        try:
            op_type = self._selected_form_type()
            operation = create_operation(
                op_type,
                day=parse_date(self.date_var.get()),
                category=Category(self.category_var.get(), op_type),
                amount=parse_amount(self.amount_var.get()),
                description=self.desc_var.get(),
            )
        except ValueError as exc:
            messagebox.showerror("Ошибка ввода", str(exc), parent=self)
            return
        self.ledger.add(operation)
        if not self._save():
            return
        self.amount_var.set("")
        self.desc_var.set("")
        self._refresh_categories_keep(operation.category.name)
        self.refresh()

    def _refresh_categories_keep(self, name: str) -> None:
        """Обновляет список категорий (мог появиться новый пункт), сохраняя выбор."""
        self._refresh_categories()
        self.category_var.set(name)

    def _delete_selected(self) -> None:
        selected = self.tree.selection()
        if not selected:
            messagebox.showinfo("Удаление", "Выберите операции в таблице.", parent=self)
            return
        if not messagebox.askyesno(
                "Удаление", f"Удалить выбранные операции: {len(selected)}?", parent=self):
            return
        for op_id in selected:
            self.ledger.remove(op_id)
        self._save()
        self.refresh()

    def _save(self) -> bool:
        try:
            self.storage.save(self.ledger)
            return True
        except OSError as exc:
            messagebox.showerror(
                "Ошибка сохранения", f"Не удалось сохранить данные:\n{exc}", parent=self)
            return False

    def _on_close(self) -> None:
        self._save()
        self.destroy()

    # ------------------------------------------------------------ Refresh
    def refresh(self) -> None:
        self._refresh_table()
        self._refresh_summary()
        self._refresh_analytics()

    def _visible_operations(self) -> list[FinancialOperation]:
        ops = sorted(self.ledger, key=lambda o: o.date, reverse=True)
        choice = self.filter_var.get()
        if choice != ALL_TYPES:
            wanted = OperationType.from_label(choice)
            ops = [op for op in ops if op.op_type is wanted]
        return ops

    def _refresh_table(self) -> None:
        self.tree.delete(*self.tree.get_children())
        for op in self._visible_operations():
            sign = "+" if op.signed_amount > 0 else "−"
            self.tree.insert(
                "", "end", iid=op.id, tags=(op.op_type.code,),
                values=(op.date.strftime(DISPLAY_DATE), op.op_type.value,
                        op.category.name, f"{sign}{money(op.amount)}", op.description))

    def _refresh_summary(self) -> None:
        summary = summarize(self.ledger)
        self.income_var.set(money(summary.income))
        self.expense_var.set(money(summary.expense))
        self.balance_var.set(money(summary.balance))
        self.balance_label.configure(
            fg=INCOME_COLOR if summary.balance >= 0 else EXPENSE_COLOR)

    def _refresh_analytics(self) -> None:
        op_type = OperationType.from_label(self.stats_type_var.get())
        self._chart_data = totals_by_category(self.ledger, op_type)
        self._chart_color = INCOME_COLOR if op_type is OperationType.INCOME else EXPENSE_COLOR
        self.stats_tree.delete(*self.stats_tree.get_children())
        for item in self._chart_data:
            self.stats_tree.insert(
                "", "end",
                values=(item.category, money(item.total), f"{item.share:.1f}%"))
        self._draw_chart()

    def _draw_chart(self) -> None:
        canvas = self.canvas
        canvas.delete("all")
        data = self._chart_data
        if not data:
            canvas.create_text(
                canvas.winfo_width() / 2, canvas.winfo_height() / 2,
                text="Нет данных", fill="#888888")
            return
        width = max(canvas.winfo_width(), 300)
        label_w, value_w, row_h, pad = 140, 110, 28, 10
        bar_max = max(width - label_w - value_w - 2 * pad, 20)
        top = data[0].total
        for i, item in enumerate(data):
            y = pad + i * row_h
            bar_len = max(int(bar_max * float(item.total / top)), 2)
            canvas.create_text(pad, y + row_h / 2 - 2, text=item.category,
                               anchor="w", width=label_w - pad)
            canvas.create_rectangle(label_w, y + 3, label_w + bar_len, y + row_h - 7,
                                    fill=self._chart_color, outline="")
            canvas.create_text(label_w + bar_len + 6, y + row_h / 2 - 2,
                               text=money(item.total), anchor="w")
        canvas.configure(scrollregion=(0, 0, width, pad * 2 + len(data) * row_h))
