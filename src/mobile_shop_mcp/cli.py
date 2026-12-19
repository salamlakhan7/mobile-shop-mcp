"""Tiny command-line tool to try the data layer by hand.

Examples:
    uv run python -m mobile_shop_mcp.cli search "vivo y20"
    uv run python -m mobile_shop_mcp.cli product CVR-VIVO-Y20
    uv run python -m mobile_shop_mcp.cli stock CBL-USBC-1M
    uv run python -m mobile_shop_mcp.cli low
    uv run python -m mobile_shop_mcp.cli sales --days 7
"""

import argparse
import json
import sys

from mobile_shop_mcp import inventory


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="mobile_shop_mcp.cli")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("search", help="search products")
    p.add_argument("text")
    p.add_argument("--limit", type=int, default=10)

    p = sub.add_parser("product", help="full details of one product")
    p.add_argument("sku")

    p = sub.add_parser("stock", help="check stock of one product")
    p.add_argument("sku")

    sub.add_parser("low", help="products that need reordering")

    p = sub.add_parser("sales", help="sales summary")
    p.add_argument("--days", type=int, default=7)

    return parser


def main() -> int:
    args = build_parser().parse_args()
    try:
        if args.command == "search":
            result = inventory.search_products(args.text, args.limit)
        elif args.command == "product":
            result = inventory.get_product(args.sku)
        elif args.command == "stock":
            result = inventory.check_stock(args.sku)
        elif args.command == "low":
            result = inventory.get_low_stock()
        else:
            result = inventory.sales_summary(args.days)
    except inventory.ShopError as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())