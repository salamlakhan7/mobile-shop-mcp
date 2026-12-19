# Mobile Shop MCP Assistant

A small [Model Context Protocol](https://modelcontextprotocol.io) (MCP) server that lets an AI assistant answer a shop owner's everyday questions about **products, stock and sales**.

The example business is a mobile accessories shop in Pakistan: back covers, tempered glass, chargers, cables, handsfree and power banks. Prices are in Rs.

> "Which products do I need to reorder?"
> "How many Vivo Y20 glass protectors are left?"
> "How did sales go this week, and what is my best seller?"

The AI app (the client) picks the right tool, the server reads the shop data, and the AI explains the answer in plain words.

## How it works

```
Owner  ->  AI app (Gemini CLI, Claude Desktop, MCP Inspector)
                |  picks a tool from the server's menu
                v
          MCP server  (server.py)      describes the tools, turns errors into clear messages
                |
                v
          Data layer  (inventory.py)   plain, tested Python functions
                |
                v
          data/products.json, data/sales.json
```

The logic lives in `inventory.py` with no MCP code, so it is tested on its own. `server.py` only describes the tools and handles errors.

## The five tools

| Tool | What it does | Example question |
|---|---|---|
| `search_products` | Finds products by name, brand, phone model, category or SKU. Every word must match. | "Do I have Vivo Y20 glass?" |
| `get_product_details` | All facts about one product. | "Show me details of CVR-VIVO-Y20." |
| `check_stock` | Units left, with a status: `in_stock`, `low_stock` or `out_of_stock`. | "How many Lightning cables are left?" |
| `list_low_stock` | Everything at or below its reorder level, plus out-of-stock items, with the shortage. | "What should I reorder?" |
| `get_sales_summary` | Sales for the last N days: revenue, units, top sellers, products with no sales. | "How did this week go?" |

**Rules chosen on purpose**

- **Low stock** means stock is *at or below* the reorder level. `shortage = reorder_level - stock`. Out-of-stock items are listed first, then the biggest shortage.
- **Sales period** ends on the most recent sale in the data, not on today's date, so results are repeatable in demos and tests.
- **Search** with no matches returns an empty list. An unknown SKU is an error, because the user asked for one specific thing.

## Sample data

Synthetic data, made for this project:

- `data/products.json`: 30 products, 5 in each of 6 categories
- `data/sales.json`: 70 sales from 2026-12-06 to 2026-12-19 (100 units, Rs 106,000)

It deliberately contains cases to find: 5 low-stock items, 2 out-of-stock items, 1 product that never sold, 3 clear best sellers, and similar names (for example Type-C Cable 1m, 2m and Samsung Original) so search is tested properly.

A product looks like this:

```json
{
  "sku": "CVR-VIVO-Y20",
  "name": "Vivo Y20 Back Cover",
  "category": "Mobile Covers",
  "brand": "Vivo",
  "compatible_model": "Vivo Y20",
  "price": 450,
  "stock": 14,
  "reorder_level": 5
}
```

A sale: `{"sale_id": "S-0001", "sku": "CBL-USBC-1M", "quantity": 1, "unit_price": 350, "date": "2026-12-06"}`. The price at the time of sale is stored on each sale because prices change later.

## Setup (Windows, macOS, Linux)

Requirements: Python 3.10 or newer, [uv](https://docs.astral.sh/uv/), Git, and Node.js (only for the MCP Inspector).

```
git clone https://github.com/salamlakhan7/mobile-shop-mcp
cd mobile-shop-mcp
uv sync
```

Check that everything works:

```
uv run pytest -q
```

Expected: `49 passed`.

## Try it without any AI

A small command-line tool calls the data layer directly:

```
uv run python -m mobile_shop_mcp.cli search "vivo y20"
uv run python -m mobile_shop_mcp.cli product CVR-VIVO-Y20
uv run python -m mobile_shop_mcp.cli stock CBL-LIGHT-1M
uv run python -m mobile_shop_mcp.cli low
uv run python -m mobile_shop_mcp.cli sales --days 7
```

## Run the MCP server

**With the MCP Inspector** (a browser tool to call the tools by hand, no AI needed):

```
uv run mcp dev src/mobile_shop_mcp/server.py
```

Click **Connect**, open **Tools > List Tools**, and run any tool.

**With an AI app.** Add this server entry to the app's MCP settings, replacing the path with the full path to your clone:

```json
{
  "mcpServers": {
    "mobile-shop": {
      "command": "uv",
      "args": [
        "--directory",
        "C:\\path\\to\\mobile-shop-mcp",
        "run",
        "python",
        "src/mobile_shop_mcp/server.py"
      ]
    }
  }
}
```

- **Gemini CLI:** save it as `.gemini/settings.json` in the project folder, run `gemini`, then type `/mcp` to see the five tools.
- **Claude Desktop:** put it in `claude_desktop_config.json`, then fully restart the app.

The server uses stdio, so the AI app starts it automatically. You never run it yourself in normal use.

## Security and error handling

- **Read-only.** No tool writes anything. All five are marked read-only for the AI app, and a test confirms the data files are unchanged after every function runs.
- **Input validation.** Text must be a non-empty string up to 100 characters. Numbers must be whole numbers in a safe range (`limit` 1 to 50, `days` 1 to 365). Booleans are rejected, because Python treats `True` as `1`.
- **Clear errors.** Bad input returns a plain message, such as `No product found with SKU 'NOPE'. Use a product search to find the correct SKU.`
- **No leaks.** File paths are fixed in code and never taken from the user. A missing data file gives a message without the path. Unexpected errors are not shown to the AI.
- **No secrets.** The server needs no API keys or network access. A scan of the repository finds no keys. Local AI-app settings (`.gemini/`) are in `.gitignore`.
- **stdout is reserved** for the MCP conversation, so the server never uses `print()`.

## Tests

```
uv run pytest -q
```

49 tests, in two files:

- `tests/test_inventory.py` (43): search rules, stock statuses, low-stock order and shortage, the 7-day and 14-day sales numbers, every bad input, and the read-only guarantee.
- `tests/test_server.py` (6): starts the real server and talks to it like an AI app. Checks the five tools, the read-only flags, descriptions and error messages.

The tests use the real sample data, so if you change it, update the expected numbers.

## Project structure

```
mobile-shop-mcp/
├── data/
│   ├── products.json
│   └── sales.json
├── src/mobile_shop_mcp/
│   ├── inventory.py    # data layer: all shop logic, no MCP code
│   ├── server.py       # MCP server: five read-only tools
│   └── cli.py          # command-line tool for trying the data layer
├── tests/
│   ├── test_inventory.py
│   └── test_server.py
├── docs/
├── pyproject.toml
└── README.md
```

## Limitations and next steps

- Data is two JSON files. A real shop would use a database (SQLite is the natural next step), and the data layer is the only file that would change.
- The server is read-only. Adding "record a sale" or "update stock" would need confirmation steps and an audit trail.
- There is no cost price, so no profit figures yet.
- It runs locally over stdio. A hosted version would need authentication.

## Demo screenshots

| | |
|---|---|
| **Five tools in the MCP Inspector** | ![tools](docs/screenshots/1-inspector-tools.png) |
| **Low-stock report** | ![low stock](docs/screenshots/2-low-stock.png) |
| **One product by SKU** | ![product details](docs/screenshots/6-product-details.png) |
| **Clear error for an unknown product** | ![error](docs/screenshots/3-error-handling.png) |
| **49 tests passing** | ![tests](docs/screenshots/4-tests-passing.png) |
| **Connected to Gemini CLI** | ![gemini](docs/screenshots/5-gemini-connected.png) |
| **Search by words ("vivo" finds 3 products)** | ![search products](docs/screenshots/6-search-products.png) |

## Technical decisions

See [docs/TECHNICAL_DECISIONS.md](docs/TECHNICAL_DECISIONS.md) for why the project is built this way.

## AI tools disclosure

The assessment allows AI development tools if their use is disclosed. This is how they were used here:

- **Claude (Anthropic)** was used as a step-by-step guide and pair programmer. It proposed the project design, wrote first drafts of `inventory.py`, `server.py`, `cli.py`, the tests and the sample data, and wrote the first draft of this README.
- **Gemini CLI** was used as the AI client to test the server with real tool calls.


## My own contribution:

- **Project choice and domain.** I chose a mobile accessories shop and asked for Pakistani market terms (Vivo, Infinix, Oppo and Samsung covers and glass, Type-C cables, Rs prices) so the project is realistic and I can explain it in plain words.
- **Data design.** I reviewed and approved the product fields, the sale fields and the six categories. I decided to leave cost price out and add fields later only if a feature needs them. I proposed using a unique SKU tag to tell similar items apart, such as two cables of different lengths.
- **Business rules.** I decided that low stock is measured against the reorder level, and that the report should show how many units are short.
- **Setup and running.** I created the repository, set up the Python environment with uv, installed Node.js, and ran every command myself. I checked the sample data files, ran the command-line tool to read each output, ran all 49 tests, and ran a scan for secrets before every push.
- **Testing with real AI clients.** I tested the server in the MCP Inspector, which showed all five tools working. Claude Desktop did not load my config file on Windows. I traced it through the logs and config folders, then switched to Gemini CLI because I could not use a paid Claude plan. Gemini connected to the server and called the tool successfully.
- **Security habits.** I kept the API key in a single terminal session only, so it never reached the repository, and I added the local AI-app settings folder to `.gitignore`.

What I can explain: how a request travels from the AI app to the tool, the inventory data layer, the low-stock and sales-period rules, and why the tools are read-only. 

What I learned: how an AI agent uses MCP tools to work with real business data. The AI app reads the server's tool descriptions, picks the right tool for the owner's question, and the server returns data from a tested data layer. I built this around a retail shop so the idea stays concrete: a question about stock or sales goes to a tool, and the answer comes back from the shop's own records.

## Author

Abdul Salam, [github.com/salamlakhan7](https://github.com/salamlakhan7)