from datetime import datetime


class Expense:
    """Represents a single expense record."""

    DATE_FORMAT = "%d-%m-%Y"

    def __init__(self, expense_id, date, category, description, amount):
        self.expense_id = int(expense_id)
        self.date = str(date).strip()
        self.category = str(category).strip()
        self.description = str(description).strip()
        self.amount = round(float(amount), 2)

    @property
    def iso_date(self):
        """Return date formatted as YYYY-MM-DD for sorting and HTML date inputs."""
        try:
            return datetime.strptime(self.date, self.DATE_FORMAT).strftime("%Y-%m-%d")
        except ValueError:
            return self.date

    def to_list(self):
        """Serialize expense to a CSV row list."""
        return [
            self.expense_id,
            self.date,
            self.category,
            self.description,
            f"{self.amount:.2f}",
        ]

    def to_dict(self):
        """Serialize expense to a JSON-friendly dictionary."""
        return {
            "id": self.expense_id,
            "date": self.date,
            "iso_date": self.iso_date,
            "category": self.category,
            "description": self.description,
            "amount": self.amount,
        }
