from datetime import datetime
import math

try:
    from .expense import Expense
    from .file_handle import FILE_NAME, read_expenses, write_expenses
except ImportError:
    from expense import Expense
    from file_handle import FILE_NAME, read_expenses, write_expenses


class ValidationError(ValueError):
    """Raised when expense input fails validation."""

    def __init__(self, message, field_errors=None):
        super().__init__(message)
        self.field_errors = field_errors or {}


class NotFoundError(LookupError):
    """Raised when a requested expense record does not exist."""


class ExpenseManager:
    """Manages CRUD operations, filtering, and validation for expenses."""

    MAX_CATEGORY_LEN = 40
    MAX_DESCRIPTION_LEN = 160
    MAX_AMOUNT = 100_000_000.0

    def __init__(self, file_path=FILE_NAME):
        self.file_path = file_path

    @staticmethod
    def normalize_date(raw_date):
        """Parse YYYY-MM-DD or DD-MM-YYYY into DD-MM-YYYY format."""
        if raw_date is None or not str(raw_date).strip():
            return datetime.now().strftime(Expense.DATE_FORMAT)

        text = str(raw_date).strip()
        for fmt in ("%Y-%m-%d", "%d-%m-%Y"):
            try:
                parsed = datetime.strptime(text, fmt)
                return parsed.strftime(Expense.DATE_FORMAT)
            except ValueError:
                continue
        raise ValueError("Use a valid date (YYYY-MM-DD or DD-MM-YYYY).")

    @classmethod
    def validate_payload(cls, category, description, amount, date=None):
        """Validate and normalize expense fields, raising ValidationError on invalid input."""
        errors = {}

        clean_category = str(category or "").strip()
        if not clean_category:
            errors["category"] = "Category is required."
        elif len(clean_category) > cls.MAX_CATEGORY_LEN:
            errors["category"] = f"Category must be {cls.MAX_CATEGORY_LEN} characters or fewer."

        clean_description = str(description or "").strip()
        if not clean_description:
            errors["description"] = "Description is required."
        elif len(clean_description) > cls.MAX_DESCRIPTION_LEN:
            errors["description"] = (
                f"Description must be {cls.MAX_DESCRIPTION_LEN} characters or fewer."
            )

        clean_amount = None
        if amount is None or str(amount).strip() == "":
            errors["amount"] = "Amount is required."
        else:
            try:
                parsed_amount = float(amount)
                if not math.isfinite(parsed_amount) or parsed_amount <= 0:
                    errors["amount"] = "Amount must be greater than 0."
                elif parsed_amount > cls.MAX_AMOUNT:
                    errors["amount"] = f"Amount cannot exceed {cls.MAX_AMOUNT:,.0f}."
                else:
                    clean_amount = round(parsed_amount, 2)
            except (ValueError, TypeError):
                errors["amount"] = "Enter a valid numeric amount."

        clean_date = None
        try:
            clean_date = cls.normalize_date(date)
        except ValueError as exc:
            errors["date"] = str(exc)

        if errors:
            first_msg = next(iter(errors.values()))
            raise ValidationError(first_msg, field_errors=errors)

        return {
            "category": clean_category,
            "description": clean_description,
            "amount": clean_amount,
            "date": clean_date,
        }

    def list_expenses(
        self,
        search=None,
        category=None,
        date_from=None,
        date_to=None,
        sort_by="date_desc",
    ):
        """Return filtered and sorted Expense objects."""
        expenses = read_expenses(self.file_path)

        if category and category.lower() != "all":
            target = category.strip().lower()
            expenses = [e for e in expenses if e.category.lower() == target]

        if search and search.strip():
            query = search.strip().lower()
            expenses = [
                e
                for e in expenses
                if query in e.description.lower()
                or query in e.category.lower()
                or query in e.date.lower()
                or query in str(e.expense_id)
            ]

        if date_from:
            iso_from = self._to_iso_date(date_from)
            if iso_from:
                expenses = [e for e in expenses if e.iso_date >= iso_from]

        if date_to:
            iso_to = self._to_iso_date(date_to)
            if iso_to:
                expenses = [e for e in expenses if e.iso_date <= iso_to]

        sort_map = {
            "date_desc": (lambda e: (e.iso_date, e.expense_id), True),
            "date_asc": (lambda e: (e.iso_date, e.expense_id), False),
            "amount_desc": (lambda e: (e.amount, e.expense_id), True),
            "amount_asc": (lambda e: (e.amount, e.expense_id), False),
            "id_desc": (lambda e: e.expense_id, True),
            "id_asc": (lambda e: e.expense_id, False),
        }
        key_fn, reverse = sort_map.get(sort_by, sort_map["date_desc"])
        expenses.sort(key=key_fn, reverse=reverse)
        return expenses

    @staticmethod
    def _to_iso_date(raw_date):
        try:
            normalized = ExpenseManager.normalize_date(raw_date)
            return datetime.strptime(normalized, Expense.DATE_FORMAT).strftime("%Y-%m-%d")
        except ValueError:
            return None

    def get_expense(self, expense_id):
        """Fetch a single expense by ID or raise NotFoundError."""
        expenses = read_expenses(self.file_path)
        for expense in expenses:
            if expense.expense_id == int(expense_id):
                return expense
        raise NotFoundError(f"Expense #{expense_id} was not found.")

    def create_expense(self, category, description, amount, date=None):
        """Validate, assign the next ID, persist, and return the new Expense."""
        cleaned = self.validate_payload(category, description, amount, date)
        expenses = read_expenses(self.file_path)
        next_id = max((e.expense_id for e in expenses), default=0) + 1

        expense = Expense(
            next_id,
            cleaned["date"],
            cleaned["category"],
            cleaned["description"],
            cleaned["amount"],
        )
        expenses.append(expense)
        write_expenses(expenses, self.file_path)
        return expense

    def update_expense(self, expense_id, category, description, amount, date=None):
        """Validate and update an existing expense by ID."""
        cleaned = self.validate_payload(category, description, amount, date)
        expenses = read_expenses(self.file_path)
        target_id = int(expense_id)

        for idx, existing in enumerate(expenses):
            if existing.expense_id == target_id:
                updated = Expense(
                    target_id,
                    cleaned["date"],
                    cleaned["category"],
                    cleaned["description"],
                    cleaned["amount"],
                )
                expenses[idx] = updated
                write_expenses(expenses, self.file_path)
                return updated

        raise NotFoundError(f"Expense #{expense_id} was not found.")

    def delete_expense(self, expense_id):
        """Delete an expense by ID and return the deleted record."""
        expenses = read_expenses(self.file_path)
        target_id = int(expense_id)

        for idx, existing in enumerate(expenses):
            if existing.expense_id == target_id:
                removed = expenses.pop(idx)
                write_expenses(expenses, self.file_path)
                return removed

        raise NotFoundError(f"Expense #{expense_id} was not found.")

    def add_expense(self):
        """Interactive CLI helper to add a new expense."""
        category = input("Category: ")
        description = input("Description: ")
        amount = input("Amount: ")
        date_input = input("Date (DD-MM-YYYY, leave blank for today): ").strip() or None

        try:
            expense = self.create_expense(category, description, amount, date_input)
            print(f"Expense #{expense.expense_id} added successfully!")
        except ValidationError as exc:
            print(f"Error: {exc}")

    def view_expenses(self):
        """Interactive CLI helper to print expenses in a clean table."""
        expenses = self.list_expenses()
        if not expenses:
            print("\nNo expenses recorded yet.")
            return

        print("\n" + "-" * 72)
        print(f"{'ID':<5} {'Date':<12} {'Category':<16} {'Description':<24} {'Amount':>10}")
        print("-" * 72)
        for e in expenses:
            desc = e.description if len(e.description) <= 22 else e.description[:19] + "..."
            cat = e.category if len(e.category) <= 14 else e.category[:11] + "..."
            print(f"{e.expense_id:<5} {e.date:<12} {cat:<16} {desc:<24} {e.amount:>10.2f}")
        print("-" * 72)
