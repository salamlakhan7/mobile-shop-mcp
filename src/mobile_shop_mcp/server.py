"""Hello World MCP server: one tool, to prove the whole chain works."""

try:
    # MCP SDK version 2.x
    from mcp.server.mcpserver import MCPServer
except ImportError:
    # MCP SDK version 1.x called the same class FastMCP
    from mcp.server.fastmcp import FastMCP as MCPServer

mcp = MCPServer("mobile-shop")


@mcp.tool()
def ping() -> str:
    """Check that the shop server is running. Returns a short greeting."""
    return "Pong! The mobile shop server is running."


if __name__ == "__main__":
    mcp.run()