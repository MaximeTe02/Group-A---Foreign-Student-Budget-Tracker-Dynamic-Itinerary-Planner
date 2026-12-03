from datetime import date, datetime

from currency_converter import SUPPORTED_CURRENCIES, convert_to_twd, get_twd_rates


def convert_from_twd(amount_twd: float, to_currency: str) -> float:
    """Convert an amount in TWD/NTD to a target currency using rates where 1 TWD = X target."""
    code = to_currency.strip().upper()
    if code in ("NTD", "TWD"):
        return round(float(amount_twd), 2)

    rates, _ = get_twd_rates()
    rate_from_twd = rates.get(code)
    if not rate_from_twd or rate_from_twd <= 0:
        raise ValueError(f"Unsupported target currency: {to_currency}")

    return round(float(amount_twd) * rate_from_twd, 2)


def convert_between_currencies(amount: float, from_currency: str, to_currency: str) -> float:
    """Convert any supported currency to any other supported currency via TWD."""
    from_code = from_currency.strip().upper()
    to_code = to_currency.strip().upper()

    if from_code not in SUPPORTED_CURRENCIES and from_code != "TWD":
        raise ValueError(f"Unsupported currency: {from_currency}")
    if to_code not in SUPPORTED_CURRENCIES and to_code != "TWD":
        raise ValueError(f"Unsupported currency: {to_currency}")

    amount_in_twd = convert_to_twd(amount, from_code)
    return convert_from_twd(amount_in_twd, to_code)


def add_expense(
    expenses: list[dict],
    amount: float,
    currency: str,
    category: str,
    display_currency: str = "NTD",
    expense_date: str | None = None,
    note: str = "",
) -> dict:
    """Add an expense, storing both original input and converted display amount."""
    if amount < 0:
        raise ValueError("Expense amount cannot be negative.")

    converted_amount = convert_between_currencies(amount, currency, display_currency)
    record = {
        "original_amount": round(float(amount), 2),
        "original_currency": currency.strip().upper(),
        "amount": converted_amount,
        "currency": display_currency.strip().upper(),
        "category": category.strip().title() or "Other",
        "date": expense_date or date.today().isoformat(),
        "note": note.strip(),
    }
    expenses.append(record)
    return record


def recalculate_expenses_display_currency(expenses: list[dict], display_currency: str) -> list[dict]:
    """Recompute each expense's `amount` and `currency` when the UI switches display currency."""
    target = display_currency.strip().upper()
    updated = []
    for item in expenses:
        new_amount = convert_between_currencies(
            item["original_amount"],
            item["original_currency"],
            target,
        )
        new_item = {**item, "amount": new_amount, "currency": target}
        updated.append(new_item)
    return updated


def calculate_category_totals(expenses: list[dict]) -> dict[str, float]:
    """Sum converted expense amounts per category."""
    totals: dict[str, float] = {}
    for item in expenses:
        cat = item["category"]
        totals[cat] = round(totals.get(cat, 0.0) + float(item["amount"]), 2)
    return totals


def calculate_days_left(end_date_str: str, today_str: str | None = None) -> int:
    """Return days remaining (minimum 0) until end_date_str (YYYY-MM-DD)."""
    end_dt = datetime.strptime(end_date_str, "%Y-%m-%d").date()
    today_dt = datetime.strptime(today_str, "%Y-%m-%d").date() if today_str else date.today()
    return max(0, (end_dt - today_dt).days)


def build_budget_summary(
    budget: float,
    expenses: list[dict],
    end_date_str: str | None = None,
    display_currency: str = "NTD",
) -> dict:
    """Compute budget summary metrics in `display_currency`."""
    if budget < 0:
        raise ValueError("Budget cannot be negative.")

    total_spent = round(sum(float(item["amount"]) for item in expenses), 2)
    remaining_budget = round(float(budget) - total_spent, 2)
    percent_used = round((total_spent / budget) * 100, 1) if budget > 0 else 0.0

    days_left = None
    daily_allowance = None
    if end_date_str:
        days_left = calculate_days_left(end_date_str)
        daily_allowance = round(max(0.0, remaining_budget) / days_left, 2) if days_left > 0 else 0.0

    return {
        "currency": display_currency.strip().upper(),
        "budget": round(float(budget), 2),
        "total_spent": total_spent,
        "remaining_budget": remaining_budget,
        "percent_used": percent_used,
        "days_left": days_left,
        "daily_allowance": daily_allowance,
        "by_category": calculate_category_totals(expenses),
    }
