from manager import ExpenseManager, NotFoundError, ValidationError
from reports import total_expense
from utils import menu


def main():
    manager = ExpenseManager()

    while True:
        menu()
        choice = input("Enter Choice: ").strip()

        if choice == "1":
            manager.add_expense()

        elif choice == "2":
            manager.view_expenses()

        elif choice == "3":
            try:
                expense_id = int(input("Enter Expense ID to edit: ").strip())
                existing = manager.get_expense(expense_id)
                print(f"Editing #{existing.expense_id} ({existing.category} - {existing.description})")
                category = input(f"Category [{existing.category}]: ").strip() or existing.category
                description = (
                    input(f"Description [{existing.description}]: ").strip()
                    or existing.description
                )
                amount = input(f"Amount [{existing.amount:.2f}]: ").strip() or existing.amount
                date = input(f"Date [{existing.date}]: ").strip() or existing.date
                manager.update_expense(expense_id, category, description, amount, date)
                print("Expense updated successfully!")
            except (ValueError, ValidationError, NotFoundError) as exc:
                print(f"Error: {exc}")

        elif choice == "4":
            try:
                expense_id = int(input("Enter Expense ID to delete: ").strip())
                removed = manager.delete_expense(expense_id)
                print(f"Deleted expense #{removed.expense_id} ({removed.description}).")
            except (ValueError, NotFoundError) as exc:
                print(f"Error: {exc}")

        elif choice == "5":
            total_expense()

        elif choice == "6":
            print("Thank You!")
            break

        else:
            print("Invalid Choice!")


if __name__ == "__main__":
    main()
