"""Display helpers for the institution's selected currency."""


def currency_code() -> str:
    from core.database import get_app_data

    value = (get_app_data("currencyName", "PKR") or "PKR").strip().upper()
    return "USD" if value == "USD" else "PKR"


def currency_symbol() -> str:
    return "$" if currency_code() == "USD" else "Rs."


def currency_prefix() -> str:
    return "$ " if currency_code() == "USD" else "PKR "


def format_currency(amount, decimals: int = 0) -> str:
    try:
        value = float(amount or 0)
    except (TypeError, ValueError):
        value = 0.0
    formatted = f"{value:,.{max(0, int(decimals))}f}"
    if currency_code() == "USD":
        return f"${formatted}"
    return f"Rs. {formatted}"
