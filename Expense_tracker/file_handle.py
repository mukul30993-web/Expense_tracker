import csv
import os

try:
    from .expense import Expense
except ImportError:
    from expense import Expense

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
FILE_NAME = os.path.join(BASE_DIR, "data.csv")
CSV_HEADERS = ["ID", "Date", "Category", "Description", "Amount"]


def create_file(file_path=FILE_NAME):
    """Ensure the CSV storage file exists with its header row."""
    if not os.path.exists(file_path) or os.path.getsize(file_path) == 0:
        with open(file_path, "w", newline="", encoding="utf-8") as file:
            writer = csv.writer(file)
            writer.writerow(CSV_HEADERS)


def read_data(file_path=FILE_NAME):
    """Read raw CSV rows including the header."""
    create_file(file_path)
    with open(file_path, "r", newline="", encoding="utf-8") as file:
        return [row for row in csv.reader(file) if any(cell.strip() for cell in row)]


def write_data(rows, file_path=FILE_NAME):
    """Write raw CSV rows (header + records) to disk."""
    with open(file_path, "w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerows(rows)


def read_expenses(file_path=FILE_NAME):
    """Read all valid Expense objects from CSV storage."""
    rows = read_data(file_path)
    expenses = []
    for row in rows[1:]:
        if len(row) < 5:
            continue
        try:
            expenses.append(Expense(row[0], row[1], row[2], row[3], row[4]))
        except (ValueError, TypeError):
            continue
    return expenses


def write_expenses(expenses, file_path=FILE_NAME):
    """Persist a list of Expense objects to CSV storage."""
    rows = [CSV_HEADERS] + [expense.to_list() for expense in expenses]
    write_data(rows, file_path)
