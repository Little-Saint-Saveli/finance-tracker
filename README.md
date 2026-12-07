# Учёт доходов и расходов

Настольное приложение на Python + Tkinter. Без внешних зависимостей (нужен только Python 3.10+ с Tkinter).

## Возможности
- добавление доходов и расходов (тип, категория, сумма, дата, описание);
- выпадающие списки типа и категорий, можно ввести новую категорию;
- таблица операций с фильтром по типу, удаление выбранных (кнопка или `Delete`);
- итоги: доходы, расходы, баланс;
- аналитика: суммы и доли по категориям + столбчатая диаграмма;
- автосохранение в `data/operations.csv` и загрузка при запуске.

## Запуск
```bash
python main.py
```
Tkinter на Linux может потребовать установки: `sudo apt install python3-tk`.

## Тесты
```bash
python -m unittest discover -s tests -v
```

## Структура
| Файл | Назначение |
|---|---|
| `finance_tracker/models.py` | `OperationType`, `Category`, абстрактный `FinancialOperation` и наследники `Income` / `Expense`, `Ledger` |
| `finance_tracker/storage.py` | `CsvStorage` — чтение/запись CSV (атомарная запись, битые строки пропускаются) |
| `finance_tracker/analytics.py` | суммы по категориям, общая сводка |
| `finance_tracker/gui.py` | окно `MainWindow` на Tkinter |
| `main.py` | точка входа |

## Формат CSV
`id,date,type,category,amount,description` — дата в ISO (`2026-12-07`), тип `income` / `expense`.
Файл в UTF-8 с BOM, открывается в Excel.

## Git / GitHub
```bash
git remote add origin https://github.com/<user>/finance-tracker.git
git branch -M main
git push -u origin main
```
