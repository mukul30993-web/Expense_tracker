from collections import defaultdict

try:
    from .file_handle import FILE_NAME, read_expenses
except ImportError:
    from file_handle import FILE_NAME, read_expenses


def get_summary(expenses=None, file_path=FILE_NAME):
    """Compute summary metrics, category breakdown, and daily trend data."""
    if expenses is None:
        expenses = read_expenses(file_path)

    total_amount = round(sum(e.amount for e in expenses), 2)
    expense_count = len(expenses)
    average_amount = round(total_amount / expense_count, 2) if expense_count else 0.0

    highest_expense = (
        max(expenses, key=lambda e: e.amount).to_dict() if expenses else None
    )

    category_totals = defaultdict(lambda: {"total": 0.0, "count": 0})
    daily_totals = defaultdict(lambda: {"total": 0.0, "count": 0, "date": ""})

    for e in expenses:
        category_totals[e.category]["total"] += e.amount
        category_totals[e.category]["count"] += 1

        daily_totals[e.iso_date]["total"] += e.amount
        daily_totals[e.iso_date]["count"] += 1
        daily_totals[e.iso_date]["date"] = e.date

    category_breakdown = []
    for cat, stats in category_totals.items():
        cat_total = round(stats["total"], 2)
        pct = round((cat_total / total_amount) * 100, 1) if total_amount > 0 else 0.0
        category_breakdown.append(
            {
                "category": cat,
                "total": cat_total,
                "count": stats["count"],
                "percentage": pct,
            }
        )
    category_breakdown.sort(key=lambda item: item["total"], reverse=True)

    daily_trend = [
        {
            "iso_date": iso_date,
            "date": info["date"],
            "total": round(info["total"], 2),
            "count": info["count"],
        }
        for iso_date, info in sorted(daily_totals.items())
    ]

    top_category = category_breakdown[0] if category_breakdown else None

    return {
        "total_amount": total_amount,
        "expense_count": expense_count,
        "average_amount": average_amount,
        "highest_expense": highest_expense,
        "top_category": top_category,
        "category_breakdown": category_breakdown,
        "daily_trend": daily_trend,
    }


def total_expense():
    """CLI helper to display total expenses."""
    summary = get_summary()
    print(f"\nTotal Expense ({summary['expense_count']} items): {summary['total_amount']:.2f}")
