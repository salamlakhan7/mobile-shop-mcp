"""Tests for the data layer (inventory.py).

They run against the real sample data in data/, so the expected numbers
below match products.json and sales.json. If you change the sample data,
update the numbers here too.
"""

import pytest

from mobile_shop_mcp import inventory
from mobile_shop_mcp.inventory import ShopError


# ---------------------------------------------------------------- search

def test_search_finds_cover_and_glass_for_one_phone():
    skus = {p["sku"] for p in inventory.search_products("vivo y20")}
    assert skus == {"CVR-VIVO-Y20", "GLS-VIVO-Y20"}


def test_search_requires_every_word_to_match():
    results = inventory.search_products("vivo y20 glass")
    assert [p["sku"] for p in results] == ["GLS-VIVO-Y20"]


def test_search_is_case_insensitive():
    assert inventory.search_products("VIVO Y20") == inventory.search_products("vivo y20")


def test_search_with_no_match_returns_empty_list_not_error():
    assert inventory.search_products("xyz") == []


def test_search_respects_limit():
    assert len(inventory.search_products("cable", limit=2)) == 2


@pytest.mark.parametrize("bad_text", ["", "   ", None, 123, "a" * 101])
def test_search_rejects_bad_text(bad_text):
    with pytest.raises(ShopError):
        inventory.search_products(bad_text)


@pytest.mark.parametrize("bad_limit", [0, -1, 51, "5", 2.5, True])
def test_search_rejects_bad_limit(bad_limit):
    with pytest.raises(ShopError):
        inventory.search_products("cable", limit=bad_limit)


# ------------------------------------------------------- product details

def test_get_product_returns_all_fields():
    product = inventory.get_product("CVR-VIVO-Y20")
    assert product["name"] == "Vivo Y20 Back Cover"
    assert product["price"] == 450
    assert set(product) == {
        "sku", "name", "category", "brand", "compatible_model",
        "price", "stock", "reorder_level",
    }


def test_get_product_ignores_case_and_spaces():
    assert inventory.get_product("  cvr-vivo-y20 ")["sku"] == "CVR-VIVO-Y20"


@pytest.mark.parametrize("bad_sku", ["NOPE-123", "", "   ", None, 42])
def test_get_product_rejects_unknown_or_bad_sku(bad_sku):
    with pytest.raises(ShopError):
        inventory.get_product(bad_sku)


# ------------------------------------------------------------ stock check

@pytest.mark.parametrize(
    "sku, stock, status",
    [
        ("CBL-USBC-1M", 30, "in_stock"),
        ("CBL-LIGHT-1M", 1, "low_stock"),
        ("CVR-TEC-SPK8", 0, "out_of_stock"),
    ],
)
def test_check_stock_status(sku, stock, status):
    result = inventory.check_stock(sku)
    assert result["stock"] == stock
    assert result["status"] == status


def test_check_stock_unknown_sku_is_an_error():
    with pytest.raises(ShopError):
        inventory.check_stock("NOPE")


# -------------------------------------------------------------- low stock

def test_low_stock_finds_five_low_and_two_out_of_stock():
    items = inventory.get_low_stock()
    assert len(items) == 7
    assert sum(i["status"] == "out_of_stock" for i in items) == 2
    assert sum(i["status"] == "low_stock" for i in items) == 5


def test_low_stock_lists_out_of_stock_first_then_biggest_shortage():
    items = inventory.get_low_stock()
    assert [i["stock"] for i in items[:2]] == [0, 0]
    low = [i for i in items if i["stock"] > 0]
    shortages = [i["shortage"] for i in low]
    assert shortages == sorted(shortages, reverse=True)


def test_low_stock_shortage_is_reorder_level_minus_stock():
    for item in inventory.get_low_stock():
        assert item["shortage"] == item["reorder_level"] - item["stock"]


def test_product_exactly_at_reorder_level_counts_as_low(monkeypatch):
    fake = [{"sku": "X-1", "name": "Test", "category": "Cables", "brand": "G",
             "compatible_model": "", "price": 100, "stock": 5, "reorder_level": 5}]
    monkeypatch.setattr(inventory, "load_products", lambda: fake)
    items = inventory.get_low_stock()
    assert len(items) == 1 and items[0]["shortage"] == 0


# ---------------------------------------------------------- sales summary

def test_sales_summary_last_7_days():
    s = inventory.sales_summary(7)
    assert s["period_start"] == "2026-12-13"
    assert s["period_end"] == "2026-12-19"
    assert s["number_of_sales"] == 29
    assert s["units_sold"] == 41
    assert s["total_revenue_rs"] == 48700
    assert s["top_by_units"][0]["sku"] == "CBL-USBC-1M"


def test_sales_summary_all_14_days():
    s = inventory.sales_summary(14)
    assert s["number_of_sales"] == 70
    assert s["total_revenue_rs"] == 106000
    assert [p["sku"] for p in s["no_sales_in_period"]] == ["HFE-REDMI-BUDS4"]


def test_sales_summary_default_is_seven_days():
    assert inventory.sales_summary() == inventory.sales_summary(7)


@pytest.mark.parametrize("bad_days", [0, -5, 366, "7", 3.5, None, True])
def test_sales_summary_rejects_bad_days(bad_days):
    with pytest.raises(ShopError):
        inventory.sales_summary(bad_days)


# ------------------------------------------------------- safety guarantees

def test_missing_data_file_gives_clear_error_without_leaking_path(monkeypatch, tmp_path):
    monkeypatch.setattr(inventory, "DATA_DIR", tmp_path)
    with pytest.raises(ShopError) as error:
        inventory.load_products()
    assert str(tmp_path) not in str(error.value)


def test_data_files_are_not_modified_by_any_function():
    before = [(inventory.DATA_DIR / n).read_bytes() for n in ("products.json", "sales.json")]
    inventory.search_products("cable")
    inventory.get_product("CVR-VIVO-Y20")
    inventory.check_stock("CBL-USBC-1M")
    inventory.get_low_stock()
    inventory.sales_summary(7)
    after = [(inventory.DATA_DIR / n).read_bytes() for n in ("products.json", "sales.json")]
    assert before == after