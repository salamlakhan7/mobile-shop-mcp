"""Tests for the MCP server itself.

These start the real server and talk to it like an AI app would, so they
check the tool list, the read-only promise and the error messages.
"""

import asyncio
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

SRC = Path(__file__).resolve().parents[1] / "src"
SERVER = str(SRC / "mobile_shop_mcp" / "server.py")

EXPECTED_TOOLS = {
    "search_products",
    "get_product_details",
    "check_stock",
    "list_low_stock",
    "get_sales_summary",
}


def run_with_server(coroutine_function):
    """Start the server, run the given async function with a session, return its result."""

    async def main():
        # PYTHONPATH lets the server find the mobile_shop_mcp package from any setup.
        params = StdioServerParameters(
            command=sys.executable, args=[SERVER], env={"PYTHONPATH": str(SRC)}
        )
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                return await coroutine_function(session)

    return asyncio.run(main())


def is_error(result) -> bool:
    flag = getattr(result, "is_error", None)
    return result.isError if flag is None else flag


def test_server_offers_exactly_the_five_expected_tools():
    async def check(session):
        return {t.name for t in (await session.list_tools()).tools}

    assert run_with_server(check) == EXPECTED_TOOLS


def test_every_tool_is_marked_read_only():
    async def check(session):
        tools = (await session.list_tools()).tools
        return [
            getattr(t.annotations, "read_only_hint", None)
            if hasattr(t.annotations, "read_only_hint")
            else t.annotations.readOnlyHint
            for t in tools
        ]

    assert all(run_with_server(check))


def test_every_tool_has_a_description():
    async def check(session):
        return [t.description for t in (await session.list_tools()).tools]

    descriptions = run_with_server(check)
    assert all(d and len(d) > 20 for d in descriptions)


def test_low_stock_tool_returns_seven_items():
    async def check(session):
        return await session.call_tool("list_low_stock", {})

    result = run_with_server(check)
    assert not is_error(result)
    assert '"count":7' in result.content[0].text.replace(" ", "")


def test_unknown_product_gives_a_clear_error_message():
    async def check(session):
        return await session.call_tool("check_stock", {"sku": "NOPE"})

    result = run_with_server(check)
    assert is_error(result)
    assert "No product found" in result.content[0].text


def test_bad_number_of_days_gives_a_clear_error_message():
    async def check(session):
        return await session.call_tool("get_sales_summary", {"days": -5})

    result = run_with_server(check)
    assert is_error(result)
    assert "between 1 and 365" in result.content[0].text