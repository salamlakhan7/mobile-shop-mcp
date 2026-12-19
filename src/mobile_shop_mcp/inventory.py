"""Data layer for the mobile accessories shop.

Plain Python functions that answer shop questions from the JSON files in
the data/ folder. There is no MCP code here on purpose: these functions can
be tested on their own, and the MCP tools will simply call them later.

Rules used everywhere in this file:
- The server is READ-ONLY. Nothing here ever writes to the data files.
- File paths are fixed. No function accepts a path from the user.
- Bad input raises ShopError with a clear, plain-words message.
"""

import json
from datetime import date, timedelta
from pathlib import Path

# Project root is two folders above this file: src/mobile_shop_mcp/inventory.py
DATA_DIR = Path(__file__).resolve().parents[2] / "data"

MAX_TEXT_LENGTH = 100
MAX_SEARCH_RESULTS = 50
MAX_DAYS = 365


class ShopError(Exception):
    """A problem we want to explain to the user in plain words."""


# ---------------------------------------------------------------- loading

def _load_json(filename: str) -> list:
    """Read one JSON file from the data folder."""
    path = DATA_DIR / filename
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except FileNotFoundError:
        # Do not reveal the full file path to the user.
        raise ShopError(f"Data file '{filename}' is missing.") from None
    except json.JSONDecodeError:
        raise ShopError(f"Data file '{filename}' is not valid JSON.") from None
    if not isinstance(data, list):
        raise ShopError(f"Data file '{filename}' has an unexpected format.")
    return data


def load_products() -> list[dict]:
    return _load_json("products.json")


def load_sales() -> list[dict]:
    return _load_json("sales.json")


# ------------------------------------------------------------- validation

def _clean_text(value, field: str) -> str:
    """Make sure a text input is a non-empty string of sensible length."""
    if not isinstance(value, str):
        raise ShopError(f"{field} must be text.")
    value = value.strip()
    if not value:
        raise ShopError(f"{field} cannot be empty.")
    if len(value) > MAX_TEXT_LENGTH:
        raise ShopError(f"{field} is too long (maximum {MAX_TEXT_LENGTH} characters).")
    return value


def _clean_int(value, field: str, minimum: int, maximum: int) -> int:
    """Make sure a number input is a whole number inside a safe range."""
    # bool is a subclass of int in Python, so True would sneak in as 1.
    if isinstance(value, bool) or not isinstance(value, int):
        raise ShopError(f"{field} must be a whole number.")
    if value < minimum or value > maximum:
        raise ShopError(f"{field} must be between {minimum} and {maximum}.")
    return value


def _find_product(sku) -> dict:
    sku = _clean_text(sku, "SKU").upper()
    for product in load_products():
        if product["sku"].upper() == sku:
            return product
    raise ShopError(
        f"No product found with SKU '{sku}'. "
        "Use a product search to find the correct SKU."
    )


# ---------------------------------------------------------------- features

def search_products(text, limit: int = 10) -> list[dict]:
    """Find products by name, brand, phone model, category or SKU.

    Every word you type must appear somewhere in the product's details,
    so 'vivo y20 glass' finds the Vivo Y20 Tempered Glass only.
    Returns an empty list when nothing matches.
    """
    text = _clean_text(text, "Search text")
    limit = _clean_int(limit, "Limit", 1, MAX_SEARCH_RESULTS)
    words = text.lower().split()

    results = []
    for p in load_products():
        haystack = " ".join(
            [p["sku"], p["name"], p["brand"], p["category"], p["compatible_model"]]
        ).lower()
        if all(word in haystack for word in words):
            results.append(p)
        if len(results) == limit:
            break
    return results


def get_product(sku) -> dict:
    """Return every fact about one product."""
    return _find_product(sku)


def _stock_status(product: dict) -> str:
    if product["stock"] == 0:
        return "out_of_stock"
    if product["stock"] <= product["reorder_level"]:
        return "low_stock"
    return "in_stock"


def check_stock(sku) -> dict:
    """How many are left, and is that okay?"""
    p = _find_product(sku)
    return {
        "sku": p["sku"],
        "name": p["name"],
        "stock": p["stock"],
        "reorder_level": p["reorder_level"],
        "status": _stock_status(p),
    }


def get_low_stock() -> list[dict]:
    """Products at or below their reorder level, including out-of-stock ones.

    'shortage' is how many units are missing to get back to the reorder level.
    Out-of-stock items come first, then the biggest shortage.
    """
    items = []
    for p in load_products():
        if p["stock"] <= p["reorder_level"]:
            items.append(
                {
                    "sku": p["sku"],
                    "name": p["name"],
                    "category": p["category"],
                    "stock": p["stock"],
                    "reorder_level": p["reorder_level"],
                    "shortage": p["reorder_level"] - p["stock"],
                    "status": _stock_status(p),
                }
            )
    items.sort(key=lambda i: (i["stock"] != 0, -i["shortage"]))
    return items


def sales_summary(days: int = 7) -> dict:
    """Sales for the last N days.

    The period ends on the most recent sale in the data (not on today's
    date), so the demo and the tests give the same answer every time.
    """
    days = _clean_int(days, "Days", 1, MAX_DAYS)
    products = {p["sku"]: p for p in load_products()}
    sales = load_sales()
    if not sales:
        raise ShopError("There is no sales data yet.")

    try:
        end = max(date.fromisoformat(s["date"]) for s in sales)
        start = end - timedelta(days=days - 1)
        window = [s for s in sales if start <= date.fromisoformat(s["date"]) <= end]
        per_sku: dict[str, dict] = {}
        for s in window:
            row = per_sku.setdefault(s["sku"], {"units": 0, "revenue": 0})
            row["units"] += s["quantity"]
            row["revenue"] += s["quantity"] * s["unit_price"]
    except (KeyError, ValueError, TypeError):
        raise ShopError("The sales data has an unexpected format.") from None

    def name_of(sku: str) -> str:
        return products[sku]["name"] if sku in products else sku

    def top(field: str) -> list[dict]:
        ranked = sorted(per_sku.items(), key=lambda kv: -kv[1][field])[:3]
        return [
            {"sku": sku, "name": name_of(sku), "units": r["units"], "revenue": r["revenue"]}
            for sku, r in ranked
        ]

    return {
        "period_start": start.isoformat(),
        "period_end": end.isoformat(),
        "days": days,
        "number_of_sales": len(window),
        "units_sold": sum(r["units"] for r in per_sku.values()),
        "total_revenue_rs": sum(r["revenue"] for r in per_sku.values()),
        "top_by_units": top("units"),
        "top_by_revenue": top("revenue"),
        "no_sales_in_period": [
            {"sku": p["sku"], "name": p["name"]}
            for p in products.values()
            if p["sku"] not in per_sku
        ],
    }