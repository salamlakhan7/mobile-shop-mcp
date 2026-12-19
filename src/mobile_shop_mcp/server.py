"""MCP server for a small mobile accessories shop.

Five READ-ONLY tools that let an AI assistant answer an owner's questions
about products, stock and sales. All the real work is done by the tested
functions in inventory.py; this file only describes the tools to the AI
and turns errors into clear messages.

Important: this server talks to the AI app over stdout. Never use print()
here, because it would corrupt the conversation. Use logging (stderr).
"""

from typing import Annotated

from pydantic import Field

from mobile_shop_mcp import inventory
from mobile_shop_mcp.inventory import ShopError

try:
    # MCP SDK version 2.x
    from mcp.server.mcpserver import MCPServer
    from mcp.server.mcpserver.exceptions import ToolError
except ImportError:
    # MCP SDK version 1.x
    from mcp.server.fastmcp import FastMCP as MCPServer
    from mcp.server.fastmcp.exceptions import ToolError

from mcp.types import ToolAnnotations

mcp = MCPServer("mobile-shop")

# Every tool only reads data. Telling the AI app this lets it treat the
# tools as safe, and it is true: no tool can change a file.
READ_ONLY = ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True)


def _run(function, *args):
    """Call an inventory function and turn our errors into tool errors.

    ShopError messages are written in plain words for the user, so they are
    safe to show. Any other (unexpected) error is NOT shown, because it could
    leak file paths or internals.
    """
    try:
        return function(*args)
    except ShopError as error:
        raise ToolError(str(error)) from None


@mcp.tool(annotations=READ_ONLY)
def search_products(
    text: Annotated[str, Field(description="Words to look for, e.g. 'vivo y20 glass' or 'type-c cable'")],
    limit: Annotated[int, Field(description="Maximum results to return (1 to 50)")] = 10,
) -> dict:
    """Search the shop's products by name, brand, phone model, category or SKU.

    Every word must match, so 'vivo y20 glass' finds only the Vivo Y20 glass.
    Returns each product with its price, stock and reorder level. An empty
    result means nothing matched, not an error.
    """
    products = _run(inventory.search_products, text, limit)
    return {"count": len(products), "products": products}


@mcp.tool(annotations=READ_ONLY)
def get_product_details(
    sku: Annotated[str, Field(description="Exact product SKU, e.g. 'CVR-VIVO-Y20'. Use search_products to find it.")],
) -> dict:
    """Get every fact about one product: name, category, brand, phone model, price, stock and reorder level."""
    return _run(inventory.get_product, sku)


@mcp.tool(annotations=READ_ONLY)
def check_stock(
    sku: Annotated[str, Field(description="Exact product SKU, e.g. 'CBL-USBC-1M'. Use search_products to find it.")],
) -> dict:
    """Check how many units of one product are left.

    The status is 'in_stock', 'low_stock' (at or below the reorder level)
    or 'out_of_stock' (zero left).
    """
    return _run(inventory.check_stock, sku)


@mcp.tool(annotations=READ_ONLY)
def list_low_stock() -> dict:
    """List every product that needs reordering.

    Includes items at or below their reorder level and items that are out of
    stock. 'shortage' is how many units are missing to get back to the
    reorder level. Out-of-stock items come first, then the biggest shortage.
    """
    items = _run(inventory.get_low_stock)
    return {"count": len(items), "items": items}


@mcp.tool(annotations=READ_ONLY)
def get_sales_summary(
    days: Annotated[int, Field(description="How many recent days to include (1 to 365)")] = 7,
) -> dict:
    """Summarise sales for the last N days.

    Returns the number of sales, units sold, total revenue in Rs, the top
    products by units and by revenue, and the products with no sales in that
    period. The period ends on the most recent sale in the records.
    """
    return _run(inventory.sales_summary, days)


if __name__ == "__main__":
    mcp.run()